"""Step 3: get the most realistic moving footage of the brief's city from free sources.

Sources (both free; search results are cached 24 h as Pixabay's API terms require):
  - Pixabay Videos (PIXABAY_API_KEY, searched with video_type=film = real camera footage only)
  - Pexels Videos  (PEXELS_API_KEY; Pexels has paused issuing new keys, existing keys still work)
Several queries are tried on every configured source; each candidate gets a realism score (real
street-level shots, Full HD, decent length; animation/3D/studio/abstract clips are rejected). The best
STREET_CLIPS clips are cut to a whole number of bars at the song's BPM and joined with short fades, so
the scene changes land on the beat. Without any key a generated animated backdrop is used instead.
"""
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path
import httpx
from app.config import settings

PEXELS_URL = "https://api.pexels.com/videos/search"
PIXABAY_URL = "https://pixabay.com/api/videos/"
FADE = 0.35            # short dissolve so cuts still feel on-beat
BARS_PER_CUT = 4

# Words in the page slug / tags that signal a real street shot.
GOOD_WORDS = ["street", "walking", "people", "pedestrian", "traffic", "crowd", "road", "alley", "market", "crossing",
              "crosswalk", "neon", "rain", "downtown", "avenue", "night", "city", "shop", "cars", "busy", "sidewalk",
              "intersection", "tram", "bus", "scooter", "motorbike", "lights", "urban", "skyline", "building"]
# Signals of footage that is not a real, natural street scene.
BAD_WORDS = ["animation", "animated", "3d", "render", "cgi", "illustration", "cartoon", "abstract", "drawing",
             "map", "logo", "text", "green-screen", "greenscreen", "studio", "posing", "portrait", "model", "close-up",
             "loop-background", "screen", "hologram", "digital", "glitch", "vfx", "particles", "fireworks-display",
             "aerial-map", "background-loop", "motion-graphics", "infographic",
             # out-of-focus light blobs are pretty but show no city at all
             "bokeh", "blur", "defocus", "out-of-focus", "unfocused"]
# Names a clip's tags may use for each city (the clip must be tagged with the brief's city).
CITY_ALIASES = {
    "TP. Hồ Chí Minh": ["ho chi minh", "saigon", "sai gon", "hochiminh"],
    "Hà Nội": ["hanoi", "ha noi"],
    "New York": ["new york", "new-york", "newyork", "nyc", "manhattan", "times square", "brooklyn"],
    "Tokyo": ["tokyo", "shibuya", "shinjuku", "akihabara", "ginza"],
    "Seoul": ["seoul", "gangnam", "myeongdong", "hongdae"],
    "Hong Kong": ["hong kong", "hong-kong", "hongkong", "kowloon", "mong kok"],
    "Los Angeles": ["los angeles", "los-angeles", "hollywood"],
    "London": ["london", "piccadilly", "soho"],
    "Bắc Kinh": ["beijing"], "Thâm Quyến": ["shenzhen"], "Quảng Châu": ["guangzhou"], "Trùng Khánh": ["chongqing"],
    "Đà Nẵng": ["da nang", "danang"], "Hội An": ["hoi an", "hoian"], "Hải Phòng": ["hai phong", "haiphong"],
    "Huế": ["hue city", "hue vietnam", "hue, vietnam"],
    "San Francisco": ["san francisco", "san-francisco"], "Las Vegas": ["las vegas", "las-vegas"],
    "Nice": ["nice france", "nice, france", "cote d'azur", "côte d'azur", "promenade des anglais"],  # "nice" alone is a common word
    "Abu Dhabi": ["abu dhabi", "abu-dhabi"], "Chiang Mai": ["chiang mai", "chiang-mai", "chiangmai"],
}
MAX_CLIPS = 40
SCENE_WORDS = {"night": "night", "rain": "rain night", "evening": "evening", "day": "day"}


def configured_sources() -> list[str]:
    return [name for name, key in (("pexels", settings.pexels_api_key), ("pixabay", settings.pixabay_api_key)) if key]


# ---------------- candidates (normalised across sources) ----------------
# {"source", "id", "text" (slug + tags, lower-case), "duration", "files": [{"link","width","height","fps"}],
#  "user", "page_url"}

def _search_pexels(query: str, portrait: bool) -> list[dict]:
    params = {"query": query, "per_page": 40, "size": "medium", "orientation": "portrait" if portrait else "landscape"}
    data = _cached_get("pexels", PEXELS_URL, params, headers={"Authorization": settings.pexels_api_key})
    out = []
    for v in data.get("videos", []):
        files = [{"link": f["link"], "width": f["width"], "height": f["height"], "fps": f.get("fps")}
                 for f in v.get("video_files", [])
                 if f.get("file_type") == "video/mp4" and f.get("width") and f.get("height") and f.get("link")]
        out.append({"source": "pexels", "id": f"pexels-{v['id']}", "text": (v.get("url") or "").lower(),
                    "duration": v.get("duration") or 0, "files": files,
                    "user": (v.get("user") or {}).get("name"), "page_url": v.get("url")})
    return out


SEARCH_CACHE_SECONDS = 24 * 3600  # Pixabay API terms: search requests must be cached for 24 hours


def _cached_get(source: str, url: str, params: dict, headers: dict | None = None) -> dict:
    """GET JSON with a 24 h on-disk cache keyed by the query (API keys are not part of the cache key)."""
    public = {k: v for k, v in params.items() if k != "key"}
    digest = hashlib.sha256(json.dumps([source, public], sort_keys=True).encode()).hexdigest()[:32]
    path = Path(settings.storage_dir) / "cache" / "search" / f"{source}-{digest}.json"
    if path.exists() and time.time() - path.stat().st_mtime < SEARCH_CACHE_SECONDS:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            pass
    r = httpx.get(url, params=params, headers=headers, timeout=30)
    r.raise_for_status()
    data = r.json()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return data


def _search_pixabay(query: str, portrait: bool) -> list[dict]:
    params = {"key": settings.pixabay_api_key, "q": query[:100], "video_type": "film", "per_page": 50,
              "safesearch": "true"}
    data = _cached_get("pixabay", PIXABAY_URL, params)
    out = []
    for h in data.get("hits", []):
        files = [{"link": f["url"], "width": f["width"], "height": f["height"], "fps": None}
                 for f in (h.get("videos") or {}).values() if f.get("url") and f.get("width") and f.get("height")]
        out.append({"source": "pixabay", "id": f"pixabay-{h['id']}",
                    "text": f"{h.get('pageURL', '')} {h.get('tags', '')}".lower(),
                    "duration": h.get("duration") or 0, "files": files,
                    "user": h.get("user"), "page_url": h.get("pageURL")})
    return out


def _best_file(c: dict, portrait: bool) -> dict | None:
    same = [f for f in c["files"] if (f["height"] > f["width"]) == portrait]
    if same:
        # ~1080p (long side 1920) is sharp in the final video and quick to download; 4K is wasted bandwidth.
        files = sorted(same, key=lambda f: (abs(max(f["width"], f["height"]) - 1920), -(f.get("fps") or 0)))
    elif portrait:
        # a landscape clip cropped to 9:16 keeps only its height: take the tallest file (up to 4K)
        # so the 1080x1920 frame is not blown up from a 1080-pixel-tall source
        files = sorted(c["files"], key=lambda f: (-min(f["height"], 2160), -(f.get("fps") or 0)))
    else:
        files = sorted(c["files"], key=lambda f: (abs(max(f["width"], f["height"]) - 1920), -(f.get("fps") or 0)))
    return files[0] if files else None


def city_names(city: str, search: str | None = None) -> list[str]:
    name = (search or city).lower()
    return CITY_ALIASES.get(city) or [name, name.replace(" ", "-")]


def _other_city(text: str, city: str) -> bool:
    """Tagged with a different known city (e.g. a Seoul clip found by a Tokyo search)."""
    from app.services.catalog import all_city_names
    own = set(city_names(city))
    return any(n in text and not any(n in o or o in n for o in own)
               for display, search in all_city_names() if display != city for n in city_names(display, search))


def realism_score(c: dict, portrait: bool, city: str | None = None, search: str | None = None) -> float:
    """Higher = more likely a sharp, real, street-level scene of `city`. -inf = reject."""
    text = c["text"]
    if city and not any(n in text for n in city_names(city, search)):
        return float("-inf")  # search engines also return other cities: the clip must be tagged with ours
    if any(w in text for w in BAD_WORDS):
        return float("-inf")
    dur = c.get("duration") or 0
    if dur < 6:
        return float("-inf")
    f = _best_file(c, portrait)
    if not f:
        return float("-inf")
    score = 2.0 * sum(1 for w in GOOD_WORDS if w in text)
    long_side = max(f["width"], f["height"])
    if portrait and f["width"] > f["height"]:
        # cropped to 9:16: sharpness depends on the source height (1080 -> 1.8x blow-up, 2160 -> none)
        score += 2 if f["height"] >= 2000 else -3 if f["height"] >= 1400 else -6
    else:
        score += 4 if long_side >= 1920 else 1 if long_side >= 1280 else -4
        score += 6 if portrait else 0      # real vertical footage is the sharpest 9:16 source
    score += 3 if 12 <= dur <= 60 else 1 if dur > 60 else 0
    score += 1 if (f.get("fps") or 30) >= 24 else 0
    return score


def pick_clips(brief: dict, portrait: bool, count: int, city: str | None = None, search: str | None = None,
               exclude: set[str] | None = None) -> list[dict]:
    """Best `count` real clips of one city (the brief's city unless `city` is given)."""
    primary = city is None or city == brief["city"]
    city = city or brief["city"]
    name = search or city
    scene = SCENE_WORDS.get(brief.get("scene", "night"), "")
    queries = list(dict.fromkeys([
        (brief.get("street_search_query") if primary else None) or f"{name} street",
        f"{name} street walking {scene}".strip(),
        f"{name} busy street people",
        f"{name} city {scene}".strip(),
    ]))
    searchers = {"pexels": _search_pexels, "pixabay": _search_pixabay}
    seen, ranked = set(exclude or ()), []
    for q in queries:
        for name in configured_sources():
            try:
                found = searchers[name](q, portrait)
            except httpx.HTTPError:
                continue  # one source failing should not stop the other
            for c in found:
                if c["id"] in seen:
                    continue
                seen.add(c["id"])
                s = realism_score(c, portrait, city, search)
                if s != float("-inf") and not _other_city(c["text"], city):
                    ranked.append((s + random.random(), c))  # small jitter = variety between runs
        if len(ranked) >= count * 4:
            break
    ranked.sort(key=lambda x: x[0], reverse=True)
    out = [dict(c, city=city) for _, c in ranked[:count]]
    return out


def segment_length(c: dict, seg: float) -> float:
    """Seconds a clip adds to the montage (see _montage: cut to seg + fade, overlapping by the fade)."""
    return max(2.0, min(seg + FADE, float(c.get("duration") or seg) - 0.3)) - FADE


def fill_clips(brief: dict, portrait: bool, seconds: float, seg: float) -> list[dict]:
    """Distinct clips covering `seconds`: the brief's city first; when its footage runs out the montage
    continues in other cities of the same country, so nothing repeats."""
    from app.services.catalog import same_country_cities
    chosen: list[dict] = []
    covered = 0.0
    for display, search in same_country_cities(brief["city"], brief.get("country", "")):
        if covered >= seconds or len(chosen) >= MAX_CLIPS:
            break
        want = min(MAX_CLIPS - len(chosen), max(1, int((seconds - covered) / max(seg - 1, 2)) + 2))
        for c in pick_clips(brief, portrait, want, display, search, {x["id"] for x in chosen}):
            if covered >= seconds:
                break
            chosen.append(c)
            covered += segment_length(c, seg)
    return chosen


def _download(url: str, path: Path):
    with httpx.stream("GET", url, timeout=300, follow_redirects=True) as r:
        r.raise_for_status()
        with path.open("wb") as out:
            for chunk in r.iter_bytes(1024 * 1024):
                out.write(chunk)


def cut_seconds(bpm: int | float | None) -> float:
    """Length of one scene = BARS_PER_CUT bars of 4 beats, kept between 4 and 10 seconds."""
    bpm = float(bpm or 120)
    bar = 4 * 60.0 / bpm
    bars = BARS_PER_CUT
    while bars * bar > 10 and bars > 1:
        bars //= 2
    while bars * bar < 4:
        bars *= 2
    return bars * bar


def fetch_street_clip(brief: dict, aspect: str, out_dir: Path, name: str,
                      song_seconds: float | None = None) -> tuple[Path, dict]:
    """Returns (montage path, info) - info lists sources, cities and credits.
    With song_seconds the montage covers the whole song with distinct clips (no looping)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.mp4"
    portrait = aspect == "9:16"
    if not configured_sources():
        _demo_clip(path, portrait, brief.get("scene", "night"))
        return path, {"source": "demo", "city": brief["city"]}

    seg = cut_seconds(brief.get("bpm"))
    if song_seconds:
        clips = fill_clips(brief, portrait, song_seconds + 1.0, seg)
    else:
        clips = pick_clips(brief, portrait, max(1, settings.street_clips))
    if not clips:
        raise RuntimeError(f"Không tìm thấy video phố thật phù hợp cho '{brief['city']}'")
    parts = []
    try:
        for i, c in enumerate(clips):
            part = out_dir / f"{name}.part{i}.mp4"
            _download(_best_file(c, portrait)["link"], part)
            parts.append((part, float(c.get("duration") or seg)))
        _montage(parts, path, portrait, seg)
    finally:
        for part, _ in parts:
            part.unlink(missing_ok=True)
    sources = sorted({c["source"] for c in clips})
    credits = [c.get("user") for c in clips]
    cities = list(dict.fromkeys(c.get("city") or brief["city"] for c in clips))
    return path, {"source": "+".join(sources), "city": brief["city"], "cities": cities, "clips": len(clips),
                  "seconds": round(sum(segment_length(c, seg) for c in clips) + FADE, 1),
                  "cut_seconds": round(seg, 2),
                  "credit": ", ".join(dict.fromkeys(x for x in credits if x)),
                  "page_url": clips[0].get("page_url"), "pages": [c.get("page_url") for c in clips]}


def _montage(parts: list[tuple[Path, float]], out: Path, portrait: bool, seg: float):
    """Normalise each clip (size, fps), cut it to `seg` seconds (on-beat), and join with short fades.

    Each clip starts a little into the shot (skips shaky starts) when it is long enough.
    """
    w, h = (1080, 1920) if portrait else (1920, 1080)
    cmd = [settings.ffmpeg_bin, "-y", "-loglevel", "error"]
    filters, lengths = [], []
    for i, (p, dur) in enumerate(parts):
        length = max(2.0, min(seg + FADE, dur - 0.3))
        start = min(2.0, max(0.0, dur - length - 0.3))
        lengths.append(length)
        cmd += ["-ss", f"{start:.2f}", "-i", str(p)]
        filters.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1,fps=30,"
                       f"trim=0:{length:.3f},setpts=PTS-STARTPTS,format=yuv420p[v{i}]")
    last, total = "v0", lengths[0]
    for i in range(1, len(parts)):
        filters.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={total - FADE:.3f}[x{i}]")
        last, total = f"x{i}", total + lengths[i] - FADE
    cmd += ["-filter_complex", ";".join(filters), "-map", f"[{last}]", "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError("Ghép cảnh phố thất bại: " + proc.stderr[-1000:])


def _demo_clip(path: Path, portrait: bool, scene: str):
    """12 s animated gradient that loosely matches the scene's colours."""
    w, h = (1080, 1920) if portrait else (1920, 1080)
    palettes = {"night": "0x0b1026:0x3a0ca3:0xf72585:0x4cc9f0", "rain": "0x0f2027:0x203a43:0x2c5364:0x6c8ea4",
                "evening": "0x2b1055:0x7597de:0xff7e5f:0xfeb47b", "day": "0x56ccf2:0x2f80ed:0xf2c94c:0x6fcf97"}
    c = palettes.get(scene, palettes["night"]).split(":")
    src = f"gradients=s={w}x{h}:c0={c[0]}:c1={c[1]}:c2={c[2]}:c3={c[3]}:n=4:speed=0.015:d=12:r=30"
    cmd = [settings.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "lavfi", "-i", src,
           "-vf", "noise=alls=8:allf=t,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("Demo backdrop failed: " + proc.stderr[-1000:])
