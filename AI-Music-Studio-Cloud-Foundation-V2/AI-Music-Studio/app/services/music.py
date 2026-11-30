"""Step 2: create the song, then master it for a loud, bass-heavy sound.

ElevenLabs Music API when ELEVENLABS_API_KEY is set; otherwise a procedural demo track (808 sub-bass,
kick, hats, chords at the brief's BPM) so the pipeline runs without paid services.
Every generated track goes through master_audio(): low-end boost, compression, limiting and loudness
normalisation to club level (BASS_BOOST_DB / TARGET_LUFS settings).
"""
import subprocess
from pathlib import Path
import httpx
import numpy as np
import soundfile as sf
import logging
from app.config import settings
from app.services.lyrics import composition_plan, prompt_with_lyrics

logger = logging.getLogger(__name__)

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/music"


def _post(body: dict) -> httpx.Response:
    return httpx.post(ELEVENLABS_URL, headers={"xi-api-key": settings.elevenlabs_api_key}, json=body, timeout=900)


def _fatal(resp: httpx.Response) -> bool:
    """Errors that another request shape cannot fix (key, permission, credits)."""
    b = resp.text
    return resp.status_code in (401, 402, 403) or "music_generation" in b or "quota" in b or "subscription" in b


def _elevenlabs(brief: dict) -> bytes:
    seconds = settings.music_length_seconds
    lyrics = brief.get("lyrics") if brief.get("vocals") in ("vi", "en") else None
    if not lyrics:
        resp = _post({"prompt": brief["music_prompt"], "music_length_ms": seconds * 1000, "force_instrumental": True})
    else:
        # vocal song: song structure with our lyrics per section (newer model), else one prompt carrying the lyrics
        resp = _post({"composition_plan": composition_plan(brief, lyrics, seconds),
                      "model_id": settings.elevenlabs_music_model})
        if resp.status_code != 200 and not _fatal(resp):
            logger.warning("Composition plan rejected (%s): %s; retrying with a lyrics prompt",
                           resp.status_code, resp.text[:300])
            resp = _post({"prompt": prompt_with_lyrics(brief, lyrics)[:4000], "music_length_ms": seconds * 1000,
                          "force_instrumental": False})
    if resp.status_code != 200:
        _raise(resp)
    return resp.content


def _raise(resp: httpx.Response):
    body = resp.text
    if "bad_prompt" in body or "bad_composition_plan" in body:
        raise RuntimeError("ElevenLabs từ chối nội dung (có thể lời/mô tả giống bài hát hoặc nghệ sĩ có thật). "
                           f"Bấm tạo lại để AI viết lời khác. Chi tiết: {body[:300]}")
    if "music_generation" in body:
        raise RuntimeError("Key ElevenLabs chưa có quyền tạo nhạc: vào elevenlabs.io/app/settings/api-keys, "
                           "bật quyền 'Music Generation' cho key (hoặc tạo key mới không giới hạn)")
    if resp.status_code == 401:
        raise RuntimeError("Key ElevenLabs không hợp lệ: kiểm tra lại ELEVENLABS_API_KEY trong .env")
    if resp.status_code in (402, 403) or "quota" in body or "subscription" in body:
        raise RuntimeError("ElevenLabs từ chối: gói hiện tại hết tín dụng hoặc không hỗ trợ tạo nhạc. "
                           f"Chi tiết: {body[:300]}")
    raise RuntimeError(f"ElevenLabs music failed ({resp.status_code}): {resp.text[:500]}")


def generate_music(brief: dict, out_dir: Path, name: str) -> tuple[Path, str]:
    """Returns (mastered mp3 path, source) where source is 'elevenlabs' or 'demo'.
    brief["vocals"] in ("vi", "en") with brief["lyrics"] = a sung song; otherwise instrumental."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / f"{name}.raw"
    if settings.elevenlabs_api_key:
        raw = raw.with_suffix(".src.mp3")
        raw.write_bytes(_elevenlabs(brief))
        source = "elevenlabs"
    else:
        raw = raw.with_suffix(".src.wav")
        sf.write(raw, demo_track(int(brief.get("bpm") or 120), settings.demo_music_seconds), 44100)
        source = "demo"
    out = out_dir / f"{name}.mp3"
    try:
        master_audio(raw, out)
    finally:
        raw.unlink(missing_ok=True)
    return out, source


def master_audio(src: Path, dst: Path):
    """Bass boost + glue compression + limiter + loudness to club level, 320 kbps MP3."""
    chain = ",".join([
        "highpass=f=28",                                            # remove inaudible rumble that eats headroom
        f"bass=g={settings.bass_boost_db}:f=65:w=0.6",              # deep sub/kick boost
        "equalizer=f=3500:t=q:w=1.2:g=1.5",                         # a little presence so the hook cuts through
        "acompressor=threshold=-20dB:ratio=3:attack=15:release=150:makeup=2",
        f"loudnorm=I={settings.target_lufs}:TP=-1.0:LRA=8",
        "alimiter=limit=0.97:level=false",
    ])
    cmd = [settings.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(src), "-af", chain,
           "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "320k", str(dst)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError("Audio mastering failed: " + proc.stderr[-1000:])


def demo_track(bpm: int, seconds: int, sr: int = 44100) -> np.ndarray:
    """Simple but punchy demo beat: 808 sub-bass, kick, clap, hats, sidechained chords, 8-bar build + drop."""
    bpm = max(60, min(bpm, 180))
    n = sr * seconds
    out = np.zeros(n)
    beat = 60.0 / bpm
    bar = beat * 4
    rng = np.random.default_rng(bpm)
    freq = lambda m: 440.0 * 2 ** ((m - 69) / 12)

    def place(sample: np.ndarray, t: float, gain: float):
        i = int(t * sr)
        if 0 <= i < n:
            j = min(n, i + len(sample))
            out[i:j] += sample[: j - i] * gain

    tk = np.arange(int(0.35 * sr)) / sr
    kick = np.tanh(2.5 * np.sin(2 * np.pi * (45 + 140 * np.exp(-tk * 35)) * tk) * np.exp(-tk * 7))
    th = np.arange(int(0.04 * sr)) / sr
    hat = np.diff(rng.standard_normal(len(th)) * np.exp(-th * 90), prepend=0)
    tc = np.arange(int(0.18 * sr)) / sr
    clap = rng.standard_normal(len(tc)) * np.exp(-tc * 22)

    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
    tb = np.arange(int(bar * sr)) / sr
    pump = np.minimum(1, (tb % beat) / (beat * 0.45)) ** 1.5           # sidechain-style ducking on each beat
    t, k = 0.0, 0
    while t < seconds:
        b = k // 4                     # bar index
        drop = (b // 8) % 2 == 1       # alternate 8-bar build / 8-bar drop
        chord = chords[b % 4]
        if k % 4 == 0:
            pad = sum(np.sin(2 * np.pi * freq(m) * tb) + 0.5 * np.sign(np.sin(2 * np.pi * freq(m + 12) * tb)) * 0.3
                      for m in chord)
            place(pad * pump * np.exp(-tb * 0.4), t, 0.05 if drop else 0.07)
            # 808: long sub sine on the root with a short pitch drop, distorted for weight
            t8 = np.arange(int(min(bar, 1.6) * sr)) / sr
            f8 = freq(chord[0] - 24) * (1 + 0.5 * np.exp(-t8 * 30))
            sub = np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(f8) / sr)) * np.exp(-t8 * 1.2)
            place(sub, t, 0.55 if drop else 0.3)
        if drop or k % 2 == 0:
            place(kick, t, 1.0)
        if k % 4 in (1, 3) and drop:
            place(clap, t, 0.35)
        place(hat, t + beat / 2, 0.22)
        if drop:
            place(hat, t + beat / 4, 0.1)
            place(hat, t + 3 * beat / 4, 0.1)
        t += beat
        k += 1

    fade = int(1.5 * sr)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    out /= max(1e-9, np.abs(out).max()) / 0.9
    return np.stack([out, out], axis=1).astype(np.float32)
