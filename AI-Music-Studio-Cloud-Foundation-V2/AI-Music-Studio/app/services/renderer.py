"""Step 4: final video = background (street montage or image) + audio visualizer + titles.

Styles:
  ring    - (tutorial reference) beat-reactive 7-colour circular spectrum around a round window onto the
            scene, song title under it, white bar spectrum below, colours cycling, 1 s soft-focus intro
  player  - (reference 2) cinematic grade + "music player" overlay: title top-left, white heartbeat pulse
            in the centre with a pause button, whole-song waveform progress bar in a glass panel
  line    - (reference 1) thin mirrored spikes along a glowing centre line, glowing disc in the middle,
            particles flying outward
  neon / mirror / wave - neon gradient bars / bars with reflection / neon waveform at the bottom

Static artwork comes from app.services.overlays; everything dynamic is FFmpeg filters driven by the audio.
"""
import subprocess
import tempfile
from pathlib import Path
from app.config import settings
from app.services import overlays as ov


class RenderError(RuntimeError):
    """FFmpeg rejected the inputs. Deterministic, so retrying will not help."""


VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}
# "none" = clean video: only the street footage, a small title and the watermark (no sound-wave effect)
STYLES = ("none", "ring", "player", "line", "neon", "mirror", "wave")
VISUALIZER_STYLES = STYLES[1:]
DEFAULT_STYLE = "none"
DEFAULT_PALETTE = ["0x00f5d4", "0x9b5de5", "0xf15bb5", "0xfee440"]
# Masks from showfreqs/showwaves: take alpha and push the faint floor to 0 so empty areas are fully clear.
CLEAN_MASK = "lutyuv=y=if(lt(val\\,40)\\,0\\,255)"
GRADES = {
    "none": "eq=contrast=1.05:saturation=1.12:brightness=-0.02,vignette=angle=PI/5",
    "default": "eq=contrast=1.07:saturation=1.22:brightness=-0.03,vignette=angle=PI/4.2",
    "player": "eq=contrast=1.08:saturation=0.95:brightness=-0.06,vignette=angle=PI/4",
    "line": "eq=contrast=1.12:saturation=0.9:brightness=-0.14,vignette=angle=PI/3.5",
}


def _size(aspect: str) -> tuple[int, int]:
    return (1080, 1920) if aspect == "9:16" else (1920, 1080)


def _ff_path(p: str) -> str:
    """Quote a path for use inside an FFmpeg filter argument (handles Windows drive colons)."""
    return "'" + str(p).replace("\\", "/").replace(":", "\\:").replace("'", "") + "'"


def _run(cmd: list[str]):
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RenderError(proc.stderr[-4000:])


def audio_duration(path: str) -> float:
    proc = subprocess.run([settings.ffprobe_bin, "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    try:
        return float(proc.stdout.strip())
    except ValueError:
        raise RenderError(f"Không đọc được thời lượng nhạc: {proc.stderr[-500:]}")


class _Graph:
    """Collects FFmpeg inputs and filter_complex chains. Input 0 = background, input 1 = audio."""

    def __init__(self, tmp: str, w: int, h: int, duration: float):
        self.tmp, self.w, self.h, self.dur = Path(tmp), w, h, duration
        self.inputs: list[str] = []
        self.filters: list[str] = []
        self.count = 0
        self._label = 0

    def add_input(self, args: list[str]) -> int:
        self.inputs += args
        self.count += 1
        return self.count - 1

    def still(self, path: str) -> int:
        return self.add_input(["-loop", "1", "-framerate", "30", "-i", str(path)])

    def file(self, name: str) -> str:
        return str(self.tmp / name)

    def label(self, prefix: str = "l") -> str:
        self._label += 1
        return f"{prefix}{self._label}"

    def f(self, chain: str):
        self.filters.append(chain)

    def overlay(self, base: str, top: str, x, y) -> str:
        out = self.label("o")
        self.f(f"[{base}][{top}]overlay=x={x}:y={y}:shortest=1[{out}]")
        return out

    def mask_fill(self, mask: str, color: str, w: int, h: int, glow_sigma: float = 0, glow_color: str | None = None,
                  glow_gain: float = 1.0) -> tuple[str, str | None]:
        """Colour a gray mask with a solid colour; optionally a blurred glow copy (separate label)."""
        core = self.label("c")
        if glow_sigma:
            m1, m2 = self.label("m"), self.label("m")
            self.f(f"[{mask}]split[{m1}][{m2}]")
            mask = m1
        self.f(f"color=c={color}:s={w}x{h}:r=30,format=rgba[{core}s];[{core}s][{mask}]alphamerge=shortest=1[{core}]")
        if not glow_sigma:
            return core, None
        glow = self.label("g")
        self.f(f"color=c={glow_color or color}:s={w}x{h}:r=30,format=rgba[{glow}s];"
               f"[{glow}s][{m2}]alphamerge=shortest=1,gblur=sigma={glow_sigma},"
               f"colorchannelmixer=aa={glow_gain}[{glow}]")
        return core, glow


# ------------------------------------------------------------------------------------------------ styles
def _bars_mask(g: _Graph, w: int, h: int, bars: int, gap_ratio: float = 0.28) -> str:
    """Spectrum as chunky bars with gaps (gray mask w x h)."""
    out = g.label("bars")
    bw = w / bars
    g.f(f"[1:a]showfreqs=s={bars}x{h}:mode=bar:ascale=log:fscale=log:win_size=2048:rate=30:colors=white,"
        f"scale={w}:{h}:flags=neighbor,format=rgba,alphaextract,"
        f"drawgrid=w={bw:.3f}:h={h * 4}:t={max(1, int(bw * gap_ratio))}:c=black,{CLEAN_MASK}[{out}]")
    return out


def _style_ring(g: _Graph, base: str, title: str | None, subtitle: str | None, palette: list[str]) -> str:
    w, h = g.w, g.h
    m = min(w, h)
    rc = int(m * 0.15)                       # radius of the round picture
    r_in, r_out = rc + int(m * 0.014), rc + int(m * 0.125)
    size = 2 * r_out + 8
    cx, cy = w // 2, int(h * (0.40 if w > h else 0.38))
    x0, y0 = cx - size // 2, cy - size // 2

    # circular spectrum: bar spectrum -> polar remap -> rainbow colour (hue cycling) + glow
    src_w, src_h = 240, r_out - r_in
    ov.polar_maps(size, r_in, r_out, src_w, src_h, g.file("xmap.png"), g.file("ymap.png"))
    ov.conic_rainbow(size, g.file("rainbow.png"))
    xi, yi, ri = g.still(g.file("xmap.png")), g.still(g.file("ymap.png")), g.still(g.file("rainbow.png"))
    spec = g.label("spec")
    g.f(f"[1:a]showfreqs=s=60x{src_h}:mode=bar:ascale=log:fscale=log:win_size=2048:rate=30:colors=white,"
        f"scale={src_w}:{src_h}:flags=neighbor,format=rgba,alphaextract,"
        f"drawgrid=w=4:h={src_h * 4}:t=1:c=black,{CLEAN_MASK}[{spec}]")
    ring_m = g.label("ringm")
    g.f(f"[{xi}:v]format=gray16[{ring_m}x];[{yi}:v]format=gray16[{ring_m}y];"
        f"[{spec}][{ring_m}x][{ring_m}y]remap=fill=black,format=gray,{CLEAN_MASK}[{ring_m}]")
    rm1, rm2 = g.label("rm"), g.label("rm")
    g.f(f"[{ring_m}]split[{rm1}][{rm2}]")
    ring, glow = g.label("ring"), g.label("rglow")
    g.f(f"[{ri}:v]format=rgb24,hue=h=t*45:s=1.15,format=rgba,split[{ring}c1][{ring}c2];"
        f"[{ring}c1][{rm1}]alphamerge=shortest=1[{ring}];"
        f"[{ring}c2][{rm2}]alphamerge=shortest=1,gblur=sigma=10,colorchannelmixer=aa=0.9[{glow}]")

    # round window onto the scene (zoomed centre of the same footage) + white frame
    ov.circle_mask(2 * rc, g.file("circle.png"))
    ov.ring_frame(size, rc, g.file("frame.png"))
    ci, fi = g.still(g.file("circle.png")), g.still(g.file("frame.png"))
    b1, b2, pic = g.label("b"), g.label("b"), g.label("pic")
    g.f(f"[{base}]split[{b1}][{b2}]")
    g.f(f"[{b2}]crop=w='min(iw,ih)*0.62':h='min(iw,ih)*0.62',scale={2 * rc}:{2 * rc},eq=saturation=1.3:contrast=1.08,format=rgba[{pic}p];"
        f"[{ci}:v]format=gray[{pic}m];[{pic}p][{pic}m]alphamerge=shortest=1[{pic}]")
    v = g.overlay(b1, glow, x0, y0)
    v = g.overlay(v, ring, x0, y0)
    v = g.overlay(v, pic, cx - rc, cy - rc)
    v = g.overlay(v, f"{fi}:v", x0, y0)

    # title under the ring, white bar spectrum under the title
    ty = cy + r_out + int(m * 0.012)
    bw = int(w * 0.8)
    th = ov.text_block(bw, [(title or "", int(m * 0.058), (255, 255, 255, 255)),
                            (subtitle or "", int(m * 0.03), (225, 230, 245, 235))], g.file("title.png"))
    v = g.overlay(v, f"{g.still(g.file('title.png'))}:v", (w - bw) // 2, ty)
    sw, sh = int(w * (0.42 if w > h else 0.7)), int(m * 0.085)
    sy = min(h - sh - int(m * 0.03), ty + th + int(m * 0.005))
    mask = _bars_mask(g, sw, sh, 48, 0.35)
    core, sglow = g.mask_fill(mask, "white", sw, sh, glow_sigma=6, glow_color="0xc4b5fd", glow_gain=0.8)
    v = g.overlay(v, sglow, (w - sw) // 2, sy)
    return g.overlay(v, core, (w - sw) // 2, sy)


def _style_player(g: _Graph, base: str, audio: str, title: str | None, subtitle: str | None) -> str:
    w, h = g.w, g.h
    m = min(w, h)
    geo = ov.player_overlay(w, h, title or "", subtitle, g.file("player.png"))

    # centre heartbeat pulse: bass-heavy waveform, strongest in the middle, flat line at the ends
    pw, ph = int(m * 0.62) // 2 * 2, int(m * 0.30) // 2 * 2
    ov.edge_fade(pw, ph, g.file("fade.png"))
    fade_i = g.still(g.file("fade.png"))
    pm = g.label("pulse")
    g.f(f"[1:a]aformat=channel_layouts=mono,lowpass=f=320,"
        f"showwaves=s={pw}x{ph}:mode=p2p:rate=30:scale=lin:draw=full:colors=white,format=rgba,alphaextract,"
        f"dilation,dilation,{CLEAN_MASK}[{pm}w];[{fade_i}:v]format=gray[{pm}f];"
        f"[{pm}w][{pm}f]blend=all_mode=multiply:shortest=1,"
        f"drawbox=x=0:y={ph // 2 - 2}:w={pw}:h=4:color=white:t=fill[{pm}]")
    core, glow = g.mask_fill(pm, "white", pw, ph, glow_sigma=7, glow_gain=0.7)
    px, py = geo["pulse_cx"] - pw // 2, geo["pulse_cy"] - ph // 2
    v = g.overlay(base, glow, px, py)
    v = g.overlay(v, core, px, py)
    v = g.overlay(v, f"{g.still(g.file('player.png'))}:v", 0, 0)

    # whole-song waveform: dim bars + bright bars revealed up to the playhead, moving playhead line
    bx, by, bw, bh = geo["bar_x"], geo["bar_y"], geo["bar_w"], geo["bar_h"]
    ov.track_waveform(audio, bw, bh, g.file("wave_dim.png"), g.file("wave_bright.png"))
    ov.reveal_mask(bw, bh, g.file("reveal.png"))
    ov.solid(4, bh + int(m * 0.02), (255, 255, 255, 255), g.file("playhead.png"))
    di, bi, mi, hi = (g.still(g.file(n)) for n in ("wave_dim.png", "wave_bright.png", "reveal.png", "playhead.png"))
    v = g.overlay(v, f"{di}:v", bx, by)
    played = g.label("played")
    dur = max(g.dur, 0.1)
    g.f(f"[{mi}:v]format=gray,crop=w={bw}:h={bh}:x='{bw}-{bw}*min(t/{dur:.3f}\\,1)':y=0[{played}r];"
        f"[{bi}:v]format=rgba,alphaextract[{played}a];"
        f"[{played}a][{played}r]blend=all_mode=multiply:shortest=1[{played}m]")
    core2, _ = g.mask_fill(f"{played}m", "white", bw, bh)
    v = g.overlay(v, core2, bx, by)
    out = g.label("o")
    g.f(f"[{v}][{hi}:v]overlay=x='{bx}+{bw}*min(t/{dur:.3f}\\,1)-2':y={by - int(m * 0.01)}:shortest=1[{out}]")
    return out


def _style_clean(g: _Graph, base: str, title: str | None, subtitle: str | None) -> str:
    """No visualizer: the city footage stays fully visible, with a small title in the lower-left safe area."""
    w, h = g.w, g.h
    if not title:
        return base
    m = min(w, h)
    sx, sy, sw, sh = ov.safe_box(w, h)
    bw = int(sw * 0.9) if h > w else int(w * 0.6)
    th = ov.text_block(bw, [(title, int(m * 0.05), (255, 255, 255, 245)),
                            (subtitle or "", int(m * 0.027), (225, 230, 245, 225))], g.file("title.png"), align="left")
    x = sx if h > w else int(w * 0.04)
    y = (sy + sh - th) if h > w else int(h - th - h * 0.06)
    return g.overlay(base, f"{g.still(g.file('title.png'))}:v", x, y)


def _style_line(g: _Graph, base: str, title: str | None, subtitle: str | None, palette: list[str]) -> str:
    w, h = g.w, g.h
    m = min(w, h)
    cy = h // 2
    accent = (palette or ["0xa855f7"])[0]

    # particles flying out from the centre (rendered once, cached)
    cache = Path(settings.storage_dir) / "cache"
    pi = g.add_input(["-stream_loop", "-1", "-i", str(ov.particles_clip(w, h, cache))])
    v = g.overlay(base, f"{pi}:v", 0, 0)

    # glowing beam along the centre line
    beam_h = int(m * 0.14) // 2 * 2
    ov.glow_beam(w, beam_h, g.file("beam.png"), accent)
    v = g.overlay(v, f"{g.still(g.file('beam.png'))}:v", 0, cy - beam_h // 2)

    # thin mirrored spikes (left half = mirror of right half), dense vertical lines, fading at the far ends
    half, sh = w // 2, int(m * 0.22) // 2 * 2
    ov.edge_fade(w, sh, g.file("lfade.png"), flat=0.0)
    fi = g.still(g.file("lfade.png"))
    sp = g.label("spk")
    g.f(f"[1:a]aformat=channel_layouts=mono,highpass=f=90,"
        f"showwaves=s={half}x{sh}:mode=cline:rate=30:scale=sqrt:draw=full:colors=white,format=rgba,alphaextract,"
        f"{CLEAN_MASK},drawgrid=w=7:h={sh * 4}:t=4:c=black,split[{sp}r][{sp}l];[{sp}l]hflip[{sp}lf];"
        f"[{sp}lf][{sp}r]hstack,{CLEAN_MASK}[{sp}h];[{fi}:v]format=gray[{sp}f];"
        f"[{sp}h][{sp}f]blend=all_mode=multiply:shortest=1[{sp}]")
    core, glow = g.mask_fill(sp, "0xf5f3ff", w, sh, glow_sigma=9, glow_color=accent, glow_gain=1.0)
    v = g.overlay(v, glow, 0, cy - sh // 2)
    v = g.overlay(v, core, 0, cy - sh // 2)

    # spinning glowing disc in the middle
    dd = int(m * 0.12) // 2 * 2
    ov.disc_icon(dd, g.file("disc.png"), accent)
    di = g.still(g.file("disc.png"))
    disc = g.label("disc")
    g.f(f"[{di}:v]format=rgba,rotate=a=t*1.6:c=none:ow=iw:oh=ih[{disc}]")
    v = g.overlay(v, disc, f"{w // 2}-overlay_w/2", f"{cy}-overlay_h/2")

    # title below the line
    bw = min(int(w * 0.8), ov.safe_box(w, h)[2])
    ov.text_block(bw, [(title or "", int(m * 0.05), (255, 255, 255, 255)),
                       (subtitle or "", int(m * 0.028), (225, 230, 245, 230))], g.file("title.png"))
    return g.overlay(v, f"{g.still(g.file('title.png'))}:v", (w - bw) // 2, int(h * (0.70 if w > h else 0.66)))


def _style_bottom(g: _Graph, base: str, style: str, title: str | None, subtitle: str | None,
                  palette: list[str]) -> str:
    """Original neon / mirror / wave styles: palette-coloured visualizer at the bottom + title top-left."""
    W, h = g.w, g.h
    sx, sy, sw, sh = ov.safe_box(W, h)
    w = sw // 2 * 2                      # visualizer width (full width in 16:9, safe width in 9:16)
    band = int(min(W, h) * 0.30)
    margin = int(h * 0.035) if sw == W else h - sy - sh
    if style == "wave":
        mask = g.label("mask")
        g.f(f"[1:a]aformat=channel_layouts=mono,highpass=f=150,lowpass=f=6000,"
            f"showwaves=s={w}x{band}:mode=p2p:rate=30:scale=sqrt:draw=full:colors=white,format=rgba,alphaextract,"
            f"dilation,dilation,dilation,{CLEAN_MASK}[{mask}]")
        viz_h = band
    else:
        bars = _bars_mask(g, w, band, 64)
        if style == "mirror":
            refl = band // 2
            mask = g.label("mask")
            g.f(f"[{bars}]split[{mask}a][{mask}b];[{mask}b]vflip,scale={w}:{refl},lutyuv=y=val*0.35[{mask}r];"
                f"[{mask}a][{mask}r]vstack[{mask}]")
            viz_h = band + refl
        else:
            mask, viz_h = bars, band
    ov.palette_strip(palette or DEFAULT_PALETTE, g.file("strip.png"))
    si = g.still(g.file("strip.png"))
    viz, glow = g.label("viz"), g.label("vglow")
    g.f(f"[{si}:v]scale={w}:{viz_h}:flags=bilinear,fps=30,scroll=horizontal=0.0025,"
        f"hue=h=35*sin(t*0.4):s=1.3,format=rgba[{viz}g];[{viz}g][{mask}]alphamerge=shortest=1,split[{viz}][{glow}r];"
        f"[{glow}r]gblur=sigma=18,colorchannelmixer=rr=1.3:gg=1.3:bb=1.3:aa=0.95[{glow}]")
    y = h - viz_h - margin if style != "mirror" or sw != W else h - viz_h
    x = (W - w) // 2
    v = g.overlay(base, glow, x, y)
    v = g.overlay(v, viz, x, y)
    if title:
        m = min(W, h)
        portrait = sw != W
        ov.text_block(int(sw * 0.98) if portrait else int(W * 0.9),
                      [(title, int(m * 0.075), (255, 255, 255, 255)),
                       (subtitle or "", int(m * 0.036), (224, 231, 255, 240))],
                      g.file("title.png"), align="left")
        tx, ty = (sx, sy + int(h * 0.02)) if portrait else (int(W * 0.05), int(W * 0.04))
        v = g.overlay(v, f"{g.still(g.file('title.png'))}:v", tx, ty)
    return v


# ------------------------------------------------------------------------------------------------ entry
def render_visualizer(audio: str, background: str, output: str, aspect: str,
                      title: str | None = None, subtitle: str | None = None,
                      style: str = DEFAULT_STYLE, palette: list[str] | None = None):
    width, height = _size(aspect)
    style = style if style in STYLES else DEFAULT_STYLE
    palette = palette or DEFAULT_PALETTE
    duration = audio_duration(audio)
    is_video = Path(background).suffix.lower() in VIDEO_EXTS

    with tempfile.TemporaryDirectory(prefix="ams-render-") as tmp:
        g = _Graph(tmp, width, height, duration)
        g.add_input(["-stream_loop", "-1", "-i", background] if is_video else ["-loop", "1", "-i", background])
        g.add_input(["-i", audio])
        grade = GRADES.get(style, GRADES["default"])
        g.f(f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,crop={width}:{height},"
            f"setsar=1,fps=30,{grade},unsharp=5:5:0.6:5:5:0,format=yuv420p[bg]")

        if style == "none":
            v = _style_clean(g, "bg", title, subtitle)
        elif style == "ring":
            v = _style_ring(g, "bg", title, subtitle, palette)
        elif style == "player":
            v = _style_player(g, "bg", audio, title, subtitle)
        elif style == "line":
            v = _style_line(g, "bg", title, subtitle, palette)
        else:
            v = _style_bottom(g, "bg", style, title, subtitle, palette)

        # 1 s soft-focus intro: a blurred copy of the first second fades away over the sharp video
        g.f(f"[{v}]split[i1][i2];[i2]trim=0:1.3,setpts=PTS-STARTPTS,gblur=sigma=36,format=rgba,"
            f"fade=t=out:st=0.15:d=1.1:alpha=1[iblur];[i1][iblur]overlay=eof_action=pass,format=yuv420p[vi]")

        # faint copyright mark in the top-left corner, above every other layer
        if settings.watermark_text.strip():
            m = min(width, height)
            ov.watermark(settings.watermark_text.strip(), max(18, int(m * 0.024)), settings.watermark_opacity,
                         g.file("watermark.png"))
            wm = g.still(g.file("watermark.png"))
            sx, sy, _, _ = ov.safe_box(width, height)
            wx, wy = (sx, sy) if height > width else (int(m * 0.018), int(m * 0.012))
            g.f(f"[vi][{wm}:v]overlay=x={wx}:y={wy}:shortest=1,format=yuv420p[v]")
        else:
            g.f("[vi]null[v]")

        cmd = [settings.ffmpeg_bin, "-y", *g.inputs,
               "-filter_complex", ";".join(g.filters), "-map", "[v]", "-map", "1:a",
               "-t", f"{duration:.3f}",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", output]
        _run(cmd)
    return output
