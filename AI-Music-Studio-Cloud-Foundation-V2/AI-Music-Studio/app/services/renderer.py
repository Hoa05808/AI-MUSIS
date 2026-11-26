import subprocess
from pathlib import Path
from app.config import settings

def render_visualizer(audio: str, image: str, output: str, aspect: str):
    if aspect == "9:16":
        width, height = 1080, 1920
    else:
        width, height = 1920, 1080

    # FFmpeg showfreqs generates a spectrum visualization driven by the audio.
    # The background image is scaled/cropped; spectrum is overlaid at bottom.
    filter_complex = (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1[bg];"
        f"[1:a]showfreqs=s={width}x{int(height*0.28)}:mode=bar:"
        f"ascale=log:fscale=log:win_size=2048:colors=0x38D9FF|0xA855F7,"
        f"format=rgba,colorchannelmixer=aa=0.88[spec];"
        f"[bg][spec]overlay=0:{int(height*0.68)}:shortest=1,format=yuv420p[v]"
    )
    cmd = [
        settings.ffmpeg_bin, "-y", "-loop", "1", "-i", image, "-i", audio,
        "-filter_complex", filter_complex, "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        output
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-4000:])
    return output
