"""Step 1a: measure how hot each of our genres is right now.

For every genre in the catalog (Vinahouse, Lofi Chill, Ballad, Rap / Hip-hop, EDM, V-Pop) we search
YouTube for music videos published in the last 30 days in the target region, sorted by views, and
add up the views of the top results. The genre with the most views is "the hottest".

Without YOUTUBE_API_KEY a deterministic sample (changes daily) is used so the pipeline still runs.
Quota note: one YouTube search costs 100 units (free quota 10,000/day); a full scan of 6 genres
costs about 606 units, a single chosen genre about 101.
"""
import datetime as dt
import random
import httpx
from app.config import settings
from app.services.catalog import GENRES, GENRE_NAMES

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
LOOKBACK_DAYS = 30
PER_GENRE = 10

# Invented sample titles (not real songs) per genre.
SAMPLE_TITLES = {
    "Vinahouse": ["Nonstop Vinahouse 2026 - Bass Cực Căng Bay Phòng", "Remix DJ Hot TikTok - Vinahouse Mới Nhất",
                  "Vinahouse Việt Mix - Quẩy Xuyên Đêm"],
    "Lofi Chill": ["Lofi Chill Việt - Nhạc Thư Giãn Học Bài Mùa Mưa", "Nhạc Chill Speed Up - Lofi Hot TikTok",
                   "Lofi Đêm Khuya - Phố Đèn Vàng"],
    "Ballad": ["Ballad Buồn Tâm Trạng - Acoustic Cover", "Ballad Việt Hay Nhất Tháng", "Piano Ballad - Lời Chưa Nói"],
    "Rap / Hip-hop": ["Rap Việt Mới - Trap Beat Cực Chất", "Hip-hop Underground - Drill Việt", "Rap Love Chill 2026"],
    "EDM": ["EDM Dance Remix - Nhạc Sàn Cực Mạnh", "EDM Festival Mix 2026", "Future House Việt Remix"],
    "V-Pop": ["V-Pop Hit Mùa Hè - Nhạc Trẻ Sôi Động", "Nhạc Trẻ Hot Tháng Này", "V-Pop Dance Cover Viral"],
}


def _sample(region: str, genres: list[str]) -> list[dict]:
    rng = random.Random(dt.date.today().isoformat() + region)
    out = []
    for g in genres:
        videos = [{"title": t, "channel": "Mẫu", "views": rng.randint(200_000, 5_000_000)} for t in SAMPLE_TITLES[g]]
        videos.sort(key=lambda v: v["views"], reverse=True)
        out.append({"genre": g, "views": sum(v["views"] for v in videos), "videos": videos})
    return out


def _youtube(region: str, genres: list[str]) -> list[dict]:
    key = settings.youtube_api_key
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lang = {"VN": "vi", "KR": "ko", "JP": "ja"}.get(region, "en")
    out = []
    with httpx.Client(timeout=20) as client:
        for g in genres:
            r = client.get(SEARCH_URL, params={
                "part": "snippet", "q": GENRES[g]["query"], "type": "video", "videoCategoryId": "10",
                "regionCode": region, "relevanceLanguage": lang, "order": "viewCount",
                "publishedAfter": since, "maxResults": PER_GENRE, "key": key})
            r.raise_for_status()
            ids = [i["id"]["videoId"] for i in r.json().get("items", []) if i.get("id", {}).get("videoId")]
            videos = []
            if ids:
                r = client.get(VIDEOS_URL, params={"part": "snippet,statistics", "id": ",".join(ids), "key": key})
                r.raise_for_status()
                for v in r.json().get("items", []):
                    videos.append({"title": v["snippet"].get("title", ""), "channel": v["snippet"].get("channelTitle", ""),
                                   "views": int(v.get("statistics", {}).get("viewCount", 0) or 0)})
            videos.sort(key=lambda v: v["views"], reverse=True)
            out.append({"genre": g, "views": sum(v["views"] for v in videos), "videos": videos})
    return out


def fetch_trends(region: str | None = None, genre: str | None = None) -> dict:
    """genre=None/'auto' scans all genres and picks the hottest; a genre name scans only that one."""
    region = (region or settings.trend_region).upper()
    chosen = genre if genre in GENRES else None
    genres = [chosen] if chosen else GENRE_NAMES
    source = "youtube" if settings.youtube_api_key else "sample"
    scores = _youtube(region, genres) if source == "youtube" else _sample(region, genres)
    scores.sort(key=lambda s: s["views"], reverse=True)
    selected = chosen or scores[0]["genre"]
    top = next(s for s in scores if s["genre"] == selected)
    return {
        "source": source, "region": region, "mode": "chosen" if chosen else "auto",
        "selected_genre": selected,
        "genre_scores": [{"genre": s["genre"], "views": s["views"],
                          "top_title": s["videos"][0]["title"] if s["videos"] else ""} for s in scores],
        "items": top["videos"],
    }
