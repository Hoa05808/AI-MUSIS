import json
import librosa
import numpy as np

def analyze_audio(path: str) -> dict:
    y, sr = librosa.load(path, sr=22050, mono=True)
    duration = float(librosa.get_duration(y=y, sr=sr))
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.asarray(tempo).reshape(-1)[0])
    rms = librosa.feature.rms(y=y)[0]
    # Downsample envelope for compact API/database payload.
    envelope = rms[::max(1, len(rms)//500)].astype(float).tolist()
    beats = librosa.frames_to_time(beat_frames, sr=sr).astype(float).tolist()
    return {"duration_seconds": duration, "bpm": bpm, "beats": beats,
            "rms_envelope": envelope, "sample_rate": sr}
