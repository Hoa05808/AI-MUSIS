"""Static graphics for the visualizer styles, drawn with Pillow/numpy and fed to FFmpeg as inputs.

Everything here is our own procedural artwork (no third-party assets).
"""
import math
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from app.config import settings

FONT_CANDIDATES = [
    "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_REGULAR = ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def font_path(bold: bool = True) -> str | None:
    if bold and settings.font_file and Path(settings.font_file).exists():
        return settings.font_file
    return next((f for f in (FONT_CANDIDATES if bold else FONT_REGULAR) if Path(f).exists()), None)


def font(size: int, bold: bool = True):
    path = font_path(bold) or font_path(True)
    return ImageFont.truetype(path, size) if path else ImageFont.load_default()


def hex_rgb(c: str) -> tuple[int, int, int]:
    c = c.replace("0x", "").replace("#", "")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


# ---------------------------------------------------------------- generic
def circle_mask(d: int, path: str, feather: int = 2):
    """White filled circle on black, slightly feathered edge (grayscale PNG)."""
    big = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    img = big.resize((d, d), Image.LANCZOS)
    if feather:
        img = img.filter(ImageFilter.GaussianBlur(feather / 2))
    img.save(path)


def palette_strip(palette: list[str], path: str, width: int = 1024):
    """1-px-high PNG blending through the palette and wrapping around (seamless when scrolled)."""
    cols = [hex_rgb(c) for c in palette] or [(255, 255, 255)]
    cols = cols + cols[:1]
    xs = np.linspace(0, len(cols) - 1, width, endpoint=False)
    k = np.minimum(xs.astype(int), len(cols) - 2)
    t = (xs - k)[:, None]
    a, b = np.array(cols)[k], np.array(cols)[k + 1]
    Image.fromarray((a + (b - a) * t).astype(np.uint8)[None, :, :], "RGB").save(path)


def text_size(draw: ImageDraw.ImageDraw, text: str, f) -> tuple[int, int]:
    l, t, r, b = draw.textbbox((0, 0), text, font=f)
    return r - l, b - t


def shadow_text(img: Image.Image, xy, text: str, f, fill=(255, 255, 255, 255), anchor="la", blur=4, alpha=170):
    """Text with a soft drop shadow (drawn on an RGBA image)."""
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((xy[0] + 2, xy[1] + 3), text, font=f, fill=(0, 0, 0, alpha), anchor=anchor)
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(img).text(xy, text, font=f, fill=fill, anchor=anchor)


def watermark(text: str, size: int, opacity: float, path: str) -> tuple[int, int]:
    """Small faint text mark (white with a soft shadow) on a transparent PNG; returns its size."""
    f = font(size, bold=False)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    tw, th = text_size(probe, text, f)
    img = Image.new("RGBA", (tw + 12, th + 14), (0, 0, 0, 0))
    shadow_text(img, (4, 3), text, f, blur=2, alpha=150)
    a = img.getchannel("A").point(lambda v: int(v * opacity))
    img.putalpha(a)
    img.save(path)
    return img.size


# ---------------------------------------------------------------- ring style
def conic_rainbow(size: int, path: str):
    """Full-saturation hue wheel (angle -> hue) for colouring the circular spectrum."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float32) - (size - 1) / 2
    hue = (np.arctan2(x, -y) / (2 * np.pi)) % 1.0
    h6 = hue * 6
    i = np.floor(h6).astype(int) % 6
    f = h6 - np.floor(h6)
    q, t = 1 - f, f
    one, zero = np.ones_like(f), np.zeros_like(f)
    r = np.choose(i, [one, q, zero, zero, t, one])
    g = np.choose(i, [t, one, one, q, zero, zero])
    b = np.choose(i, [zero, zero, t, one, one, q])
    rgb = (np.stack([r, g, b], -1) * 255).astype(np.uint8)
    Image.fromarray(rgb, "RGB").save(path)


def polar_maps(size: int, r_in: float, r_out: float, src_w: int, src_h: int, xmap_path: str, ymap_path: str):
    """16-bit remap tables that bend a horizontal bar spectrum (src_w x src_h, bars rising upward) into a
    ring: angle -> x (mirrored left/right, low frequencies at the top), radius -> y (bars grow outward)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64) - (size - 1) / 2
    r = np.hypot(x, y)
    ang = np.abs(np.arctan2(x, -y)) / np.pi           # 0 at top, 1 at bottom, mirrored
    sx = np.clip(ang * (src_w - 1), 0, src_w - 1)
    sy = (src_h - 1) - (r - r_in) / (r_out - r_in) * (src_h - 1)
    outside = (r < r_in) | (r > r_out)
    sx[outside] = 65535
    sy[outside] = 65535
    Image.fromarray(np.round(sx).astype(np.uint16)).save(xmap_path)
    Image.fromarray(np.round(np.clip(sy, 0, 65535)).astype(np.uint16)).save(ymap_path)


def ring_frame(size: int, r_pic: int, path: str):
    """Thin white circle around the centre picture with a soft glow (RGBA)."""
    img = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size
    for w, a in ((18, 60), (10, 120), (5, 255)):
        rr = r_pic * 2 + w // 2
        d.ellipse((c - rr, c - rr, c + rr, c + rr), outline=(255, 255, 255, a), width=w)
    img = img.resize((size, size), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.6))
    img.save(path)


def text_block(width: int, lines: list[tuple[str, int, tuple]], path: str, align: str = "center") -> int:
    """Lines of shadowed text centred in a transparent strip; returns its height."""
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    heights = [text_size(probe, t or " ", font(sz))[1] for t, sz, _ in lines]
    gap = 10
    h = sum(heights) + gap * (len(lines) - 1) + 24
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    y = 8
    for (t, sz, color), lh in zip(lines, heights):
        if t:
            x = width // 2 if align == "center" else 0
            shadow_text(img, (x, y), t, font(sz), fill=color, anchor="ma" if align == "center" else "la")
        y += lh + gap
    img.save(path)
    return h


# ---------------------------------------------------------------- player style
def safe_box(w: int, h: int) -> tuple[int, int, int, int]:
    """(x, y, width, height) of the area phones never cover. Portrait 9:16 is shown zoomed to fill on
    tall phones (sides cut ~9%) and has the status bar / app buttons at top and bottom."""
    if h > w:
        x, y = int(w * 0.09), int(h * 0.06)
        return x, y, w - 2 * x, h - y - int(h * 0.10)
    return 0, 0, w, h


def player_overlay(w: int, h: int, title: str, subtitle: str | None, path: str) -> dict:
    """Static 'music player' UI inside the safe area (see safe_box)."""
    sx, sy, sw, sh = safe_box(w, h)
    if (sw, sh) != (w, h):
        geo = _player_overlay(sw, sh, title, subtitle, path)
        full = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        full.alpha_composite(Image.open(path).convert("RGBA"), (sx, sy))
        full.save(path)
        geo = dict(geo, pulse_cx=geo["pulse_cx"] + sx, pulse_cy=geo["pulse_cy"] + sy,
                   bar_x=geo["bar_x"] + sx, bar_y=geo["bar_y"] + sy)
        return geo
    return _player_overlay(w, h, title, subtitle, path)


def _player_overlay(w: int, h: int, title: str, subtitle: str | None, path: str) -> dict:
    """Static 'music player' UI: title top-left with close icon, icons top-right, centre pause button,
    translucent glass bar at the bottom. Returns geometry used by the dynamic layers."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = min(w, h)
    pad = int(m * 0.045)
    # top-left: close icon + title
    ic = int(m * 0.05)
    d.ellipse((pad, pad, pad + ic, pad + ic), fill=(0, 0, 0, 70), outline=(255, 255, 255, 90), width=2)
    k = ic * 0.3
    cx, cy = pad + ic / 2, pad + ic / 2
    d.line((cx - k, cy - k, cx + k, cy + k), fill=(255, 255, 255, 235), width=max(2, ic // 14))
    d.line((cx - k, cy + k, cx + k, cy - k), fill=(255, 255, 255, 235), width=max(2, ic // 14))
    shadow_text(img, (pad + ic + int(m * 0.02), int(cy)), title, font(int(m * 0.034)), anchor="lm")
    if subtitle:
        shadow_text(img, (pad + ic + int(m * 0.02), int(cy + m * 0.042)), subtitle,
                    font(int(m * 0.024), bold=False), fill=(225, 230, 245, 235), anchor="lm")
    # top-right: two round icons
    for i in range(2):
        x0 = w - pad - ic - i * int(ic * 1.35)
        d.ellipse((x0, pad, x0 + ic, pad + ic), fill=(0, 0, 0, 60), outline=(255, 255, 255, 80), width=2)
        if i == 0:   # list icon
            for j in range(3):
                yy = pad + ic * (0.34 + 0.16 * j)
                d.line((x0 + ic * 0.3, yy, x0 + ic * 0.7, yy), fill=(255, 255, 255, 230), width=max(2, ic // 16))
        else:        # share icon (arrow up from tray)
            d.line((x0 + ic / 2, pad + ic * 0.28, x0 + ic / 2, pad + ic * 0.62), fill=(255, 255, 255, 230), width=max(2, ic // 16))
            d.line((x0 + ic * 0.36, pad + ic * 0.42, x0 + ic / 2, pad + ic * 0.28), fill=(255, 255, 255, 230), width=max(2, ic // 16))
            d.line((x0 + ic * 0.64, pad + ic * 0.42, x0 + ic / 2, pad + ic * 0.28), fill=(255, 255, 255, 230), width=max(2, ic // 16))
            d.line((x0 + ic * 0.3, pad + ic * 0.72, x0 + ic * 0.7, pad + ic * 0.72), fill=(255, 255, 255, 230), width=max(2, ic // 16))
    # centre pause button
    pr = int(m * 0.075)
    pcx, pcy = w // 2, int(h * 0.47)
    d.ellipse((pcx - pr, pcy - pr, pcx + pr, pcy + pr), fill=(255, 255, 255, 55), outline=(255, 255, 255, 110), width=2)
    bw, bh = pr * 0.16, pr * 0.62
    for sx in (-1, 1):
        x0 = pcx + sx * pr * 0.22 - bw / 2
        d.rounded_rectangle((x0, pcy - bh / 2, x0 + bw, pcy + bh / 2), radius=bw / 2, fill=(255, 255, 255, 235))
    # bottom glass bar
    gx0, gx1 = int(w * 0.06), int(w * 0.94)
    gh = int(m * 0.095)
    gy0 = h - pad - gh
    glass = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.rounded_rectangle((gx0, gy0, gx1, gy0 + gh), radius=gh // 2, fill=(255, 255, 255, 38), outline=(255, 255, 255, 70), width=2)
    img = Image.alpha_composite(glass, img)
    img.save(path)
    inner = int(gh * 0.5)
    return {"pulse_cx": pcx, "pulse_cy": pcy, "pause_r": pr,
            "bar_x": gx0 + gh // 2, "bar_w": (gx1 - gx0) - gh, "bar_y": gy0 + (gh - inner) // 2, "bar_h": inner}


def track_waveform(audio: str, width: int, height: int, dim_path: str, bright_path: str, bars: int = 160):
    """Whole-song waveform as thin rounded white bars: a dim copy (unplayed) and a bright copy (played)."""
    import librosa
    y, _ = librosa.load(audio, sr=8000, mono=True)
    if len(y) == 0:
        y = np.zeros(8000)
    chunks = np.array_split(np.abs(y), bars)
    peaks = np.array([np.sqrt(np.mean(c ** 2)) if len(c) else 0 for c in chunks])
    peaks = peaks / (peaks.max() or 1)
    peaks = 0.12 + 0.88 * np.sqrt(peaks)
    step = width / bars
    bw = max(2, int(step * 0.45))
    for path, alpha in ((dim_path, 110), (bright_path, 255)):
        img = Image.new("RGBA", (width * 2, height * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for i, p in enumerate(peaks):
            x = int((i + 0.5) * step * 2)
            bh = max(4, int(p * height * 2 * 0.92))
            d.rounded_rectangle((x - bw, height - bh / 2, x + bw, height + bh / 2), radius=bw, fill=(255, 255, 255, alpha))
        img.resize((width, height), Image.LANCZOS).save(path)


def reveal_mask(width: int, height: int, path: str):
    """2*width x height: left half white, right half black. Cropping a sliding window reveals progress."""
    img = Image.new("L", (width * 2, height), 0)
    ImageDraw.Draw(img).rectangle((0, 0, width - 1, height), fill=255)
    img.save(path)


def solid(width: int, height: int, rgba: tuple, path: str):
    Image.new("RGBA", (width, height), rgba).save(path)


def edge_fade(width: int, height: int, path: str, flat: float = 0.18):
    """Horizontal weight: 0 at both ends (flat line), 1 in the middle - makes the pulse look like a heartbeat."""
    x = np.linspace(0, 1, width)
    wgt = np.clip((np.minimum(x, 1 - x) - flat) / 0.18, 0, 1)
    wgt = wgt ** 1.5
    Image.fromarray((np.tile(wgt, (height, 1)) * 255).astype(np.uint8), "L").save(path)


# ---------------------------------------------------------------- line style
def disc_icon(d: int, path: str, glow: str = "0xa855f7"):
    """Glowing white vinyl/disc icon (RGBA), drawn at 2x then downsampled."""
    S = d * 2
    img = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    c, r = S, S * 0.5
    gc = hex_rgb(glow)
    ImageDraw.Draw(gl).ellipse((c - r * 1.35, c - r * 1.35, c + r * 1.35, c + r * 1.35), fill=gc + (200,))
    img.alpha_composite(gl.filter(ImageFilter.GaussianBlur(r * 0.35)))
    dr = ImageDraw.Draw(img)
    dr.ellipse((c - r, c - r, c + r, c + r), fill=(250, 250, 255, 255))
    for k, a in ((0.78, 70), (0.62, 55)):
        rr = r * k
        dr.arc((c - rr, c - rr, c + rr, c + rr), start=200, end=290, fill=gc + (a + 120,), width=max(3, int(r * 0.06)))
        dr.arc((c - rr, c - rr, c + rr, c + rr), start=20, end=110, fill=gc + (a + 120,), width=max(3, int(r * 0.06)))
    dr.ellipse((c - r * 0.3, c - r * 0.3, c + r * 0.3, c + r * 0.3), fill=(40, 20, 70, 255))
    dr.ellipse((c - r * 0.1, c - r * 0.1, c + r * 0.1, c + r * 0.1), fill=(250, 250, 255, 255))
    img.resize((S, S), Image.LANCZOS).save(path)


def glow_beam(width: int, height: int, path: str, color: str = "0xa855f7"):
    """Horizontal neon beam: bright thin core with wide soft glow, fading towards the ends."""
    rgb = hex_rgb(color)
    yy = np.linspace(-1, 1, height)[:, None]
    xx = np.linspace(-1, 1, width)[None, :]
    a = np.exp(-(yy / 0.10) ** 2) * 0.9 + np.exp(-(yy / 0.45) ** 2) * 0.35
    a = a * np.clip(1.15 - np.abs(xx) ** 2.2, 0, 1)
    rgba = np.zeros((height, width, 4), np.uint8)
    rgba[..., :3] = rgb
    core = np.exp(-(yy / 0.03) ** 2) * np.clip(1 - np.abs(xx) ** 3, 0, 1)
    rgba[..., :3] = np.clip(np.array(rgb) * (1 - core[..., None]) + 255 * core[..., None], 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(np.maximum(a, core) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(path)


def particles_clip(w: int, h: int, cache_dir: Path, seconds: float = 4.0, fps: int = 30, count: int = 220) -> Path:
    """Seamlessly looping 'warp' particles flying out from the centre, rendered once and cached (MOV with alpha)."""
    out = cache_dir / f"particles_{w}x{h}_v1.mov"
    if out.exists():
        return out
    cache_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    ang = rng.uniform(0, 2 * np.pi, count)
    phase = rng.uniform(0, 1, count)
    speed = rng.choice([1, 1, 2], count)           # integer loops per clip -> seamless
    maxr = math.hypot(w, h) / 2
    frames = int(seconds * fps)
    tmp = out.with_suffix(".tmp.mov")
    proc = subprocess.Popen([settings.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
                             "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "qtrle", str(tmp)],
                            stdin=subprocess.PIPE)
    for f in range(frames):
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        p = (phase + speed * f / frames) % 1.0
        r = (p ** 1.8) * maxr                      # accelerate outward
        length = 6 + p * maxr * 0.06
        alpha = np.clip(np.sin(p * np.pi) * 1.4, 0, 1)
        for a, rr, ln, al in zip(ang, r, length, alpha):
            if rr < min(w, h) * 0.06:
                continue
            x0, y0 = w / 2 + np.cos(a) * rr, h / 2 + np.sin(a) * rr
            x1, y1 = w / 2 + np.cos(a) * (rr + ln), h / 2 + np.sin(a) * (rr + ln)
            d.line((x0, y0, x1, y1), fill=(255, 255, 255, int(200 * al)), width=2)
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("Could not render particle overlay")
    tmp.replace(out)
    return out
