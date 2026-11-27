"""Step 1b: turn the genre trend scan into a creative brief (title, music prompt, city/street).

The genre is fixed by the trend scan (hottest genre, or the one the user chose). Claude writes the
rest when ANTHROPIC_API_KEY is set; otherwise a rule-based brief is built from the genre catalog.
Either way the city avoids ones already used.
"""
import json
import logging
import random
from app.config import settings
from app.services.catalog import CITIES, GENRES, palette_for, pick_city

logger = logging.getLogger(__name__)

BRIEF_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Original, catchy Vietnamese song title (2-5 words)"},
        "bpm": {"type": "integer"},
        "mood": {"type": "string", "description": "Mood in Vietnamese"},
        "music_prompt": {"type": "string", "description": "English prompt for an AI music generator, instrumental, no artist or song names"},
        "city": {"type": "string"},
        "country": {"type": "string", "description": "Country name in Vietnamese"},
        "street_search_query": {"type": "string", "description": "English stock-footage query for a REAL street-level scene in that city, e.g. 'Tokyo shibuya street walking night'"},
        "scene": {"type": "string", "enum": ["night", "rain", "evening", "day"]},
        "reasoning": {"type": "string", "description": "1-2 sentences in Vietnamese: what in the trend inspired this and why this city fits"},
    },
    "required": ["title", "bpm", "mood", "music_prompt", "city", "country", "street_search_query", "scene", "reasoning"],
    "additionalProperties": False,
}

SYSTEM = (
    "You are the creative director of a channel that publishes ORIGINAL AI-generated music videos for young "
    "Vietnamese listeners. Each video pairs one new song with real street footage from a city somewhere in the "
    "world. Design one new song in the given genre, inspired by what is trending in it. The music must be "
    "addictive and catchy for Gen Z, with a heavy, punchy bass and a hook people want to replay. Never copy or "
    "reference specific songs, melodies, lyrics or artist names - describe only instruments, tempo, energy and "
    "mood. Pick a city/street whose real atmosphere fits the music, and never pick a city from the already-used list."
)


def _finish(brief: dict, genre: str, source: str) -> dict:
    g = GENRES[genre]
    brief["genre"] = genre
    brief["palette"] = palette_for(genre)
    brief.setdefault("bpm", g["bpm"])
    # Keep the bass/energy requirements even if the writer softened them.
    if "bass" not in brief.get("music_prompt", "").lower():
        brief["music_prompt"] = brief.get("music_prompt", "") + ", heavy punchy deep bass"
    brief["source"] = source
    return brief


def _rule_based(trends: dict, used: set[str]) -> dict:
    genre = trends["selected_genre"]
    g = GENRES[genre]
    city = pick_city(g["scene"], used)
    why = ("đang hot nhất trong các thể loại" if trends.get("mode") == "auto" else "theo lựa chọn của bạn")
    return _finish({
        "title": random.choice(g["titles"]), "bpm": g["bpm"], "mood": g["mood"], "music_prompt": g["music_prompt"],
        "city": city["city"], "country": city["country"], "street_search_query": city["query"], "scene": g["scene"],
        "reasoning": f"{genre} {why}; phố {city['city']} hợp không khí {g['mood']}.",
    }, genre, "rules")


def _claude(trends: dict, used: set[str]) -> dict:
    import anthropic
    genre = trends["selected_genre"]
    g = GENRES[genre]
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    ranking = "\n".join(f"- {s['genre']}: {s['views']:,} views in 30 days" for s in trends.get("genre_scores", []))
    top = "\n".join(f"- {v['title']} ({v.get('views', 0):,} views)" for v in trends["items"][:10])
    prompt = (f"Market: {trends['region']}. Genre heat ranking:\n{ranking}\n\n"
              f"Chosen genre: {genre}. Top recent videos in this genre:\n{top}\n\n"
              f"Reference sound for {genre}: {g['music_prompt']} (typical tempo {g['bpm']} BPM)\n"
              f"Already-used cities (do not repeat): {', '.join(sorted(used)) or 'none'}\n"
              f"Example cities: {', '.join(c['city'] for c in CITIES)}\n\n"
              "Write the brief for the next video.")
    response = client.beta.messages.create(
        model=settings.anthropic_model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"format": {"type": "json_schema", "schema": BRIEF_SCHEMA}},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to write the brief")
    text = next(b.text for b in response.content if b.type == "text")
    return _finish(json.loads(text), genre, "claude")


def make_brief(trends: dict, used_cities: set[str]) -> dict:
    if settings.anthropic_api_key:
        try:
            return _claude(trends, used_cities)
        except Exception:
            logger.exception("Claude brief failed; falling back to rule-based brief")
    return _rule_based(trends, used_cities)
