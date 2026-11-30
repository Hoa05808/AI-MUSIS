"""Vocal songs: original lyrics + an ElevenLabs composition plan (song structure with lyrics per section).

Lyrics are written by Claude when ANTHROPIC_API_KEY is set, otherwise taken from built-in original
templates (per genre family and language) with the song title and city filled in. Never copies
existing songs: ElevenLabs also rejects copyrighted lyrics or artist names.
"""
import json
import logging
from app.config import settings

logger = logging.getLogger(__name__)

VOCALS = ("none", "vi", "en")
LANG_NAME = {"vi": "Vietnamese", "en": "English"}
SECTIONS = ["Verse 1", "Pre-Chorus", "Chorus", "Verse 2", "Outro"]

FAMILY = {"Vinahouse": "party", "EDM": "party", "V-Pop": "party", "Lofi Chill": "chill", "Ballad": "chill",
          "Rap / Hip-hop": "rap"}

VOCAL_STYLE = {
    "party": ["energetic young pop vocals", "catchy sing-along chorus", "vocal chops"],
    "chill": ["soft emotional young vocals", "intimate breathy delivery", "warm harmonies"],
    "rap": ["confident rap vocals with tight flow", "melodic sung hook in the chorus"],
}

TEMPLATES = {
    ("party", "vi"): {
        "Verse 1": ["Đèn phố {city} lung linh khắp lối", "Nhịp tim mình hoà theo tiếng bass rung",
                    "Bỏ lại hết những âu lo ngày cũ", "Đêm nay mình chỉ cần sống hết mình"],
        "Pre-Chorus": ["Giơ tay lên nào, đừng ngừng lại", "Cảm nhận nhịp điệu đang lớn dần"],
        "Chorus": ["{title}, cháy lên đi đêm nay", "Quẩy cho tan hết những mệt nhoài",
                   "{title}, ta cứ bay thật cao", "Thành phố này là của chúng ta"],
        "Verse 2": ["Ánh neon phản chiếu trên mặt đường", "Bạn bè quanh đây cùng chung một nhịp",
                    "Không cần lý do cũng chẳng cần ai hiểu", "Chỉ cần âm nhạc và chút tự do"],
        "Outro": ["Đêm {city} chưa muốn ngủ", "Mình vẫn còn đây, vẫn còn say"],
    },
    ("chill", "vi"): {
        "Verse 1": ["Mưa rơi nhẹ trên phố {city}", "Ly cà phê nguội tự bao giờ",
                    "Em đi qua như một cơn gió", "Để lại anh với những vần thơ"],
        "Pre-Chorus": ["Có những điều mình chẳng thể nói", "Chỉ biết giữ trong tim thôi"],
        "Chorus": ["{title}, nhẹ nhàng như hơi thở", "Ký ức ùa về giữa đêm mơ",
                   "{title}, dù xa cách bao lâu", "Lòng vẫn nhớ một người ở đâu"],
        "Verse 2": ["Đèn vàng soi bóng ai trên lối", "Bước chân quen giờ đã lạc trôi",
                    "Thành phố vẫn thế, vẫn đông người", "Chỉ thiếu một nụ cười của em thôi"],
        "Outro": ["Phố {city} đêm nay dịu dàng", "Để anh nhớ em thêm một lần"],
    },
    ("rap", "vi"): {
        "Verse 1": ["Yeah, {city} về đêm, phố lên đèn", "Bước đi giữa dòng người không quen",
                    "Mang giấc mơ lớn trong đôi giày cũ", "Từng câu rap là từng bước đi lên"],
        "Pre-Chorus": ["Không ai cho, phải tự mình giành lấy", "Nghe nhịp beat này, cả thành phố thức dậy"],
        "Chorus": ["{title}, đi lên từ con số không", "Mồ hôi đổ ra cho giấc mơ thành công",
                   "{title}, không dừng, không lùi bước", "Cả thế giới sẽ biết tên mình mai sau"],
        "Verse 2": ["Ngày xưa bị chê, giờ thì im lặng hết", "Viết từng dòng bằng cả trái tim",
                    "Anh em sát cánh, không ai bỏ cuộc", "Bass đập mạnh như nhịp tim đang tìm"],
        "Outro": ["{city}, đêm nay là của tụi mình", "Yeah, cứ thế mà đi"],
    },
    ("party", "en"): {
        "Verse 1": ["City lights are calling out in {city} tonight", "Feel the bass inside your chest, it's gonna be alright",
                    "Leave the worries far behind, we're running free", "Every heartbeat in the crowd becomes a melody"],
        "Pre-Chorus": ["Hands up high, don't let it stop", "Feel it rising to the top"],
        "Chorus": ["We go higher, higher, under neon skies", "Dancing like there's no tomorrow in our eyes",
                   "We go higher, higher, never coming down", "Tonight we own the city, tonight we own the town"],
        "Verse 2": ["Reflections on the wet street, colours everywhere", "Strangers turning into friends, electric in the air",
                    "No reason and no rules, just the rhythm and the night", "Turn it up a little louder, hold on tight"],
        "Outro": ["{city} never sleeps", "And neither do we"],
    },
    ("chill", "en"): {
        "Verse 1": ["Rain is falling soft on the streets of {city}", "Coffee going cold, still thinking of you and me",
                    "You passed by like a summer breeze", "Left me with these quiet melodies"],
        "Pre-Chorus": ["Some words I never said", "Still playing in my head"],
        "Chorus": ["Slow down, let the city lights fade", "Memories that never go away",
                   "Slow down, even when we're far apart", "You're still the rhythm of my heart"],
        "Verse 2": ["Yellow street lamps, shadows on the way", "Footsteps that I knew have gone astray",
                    "The city's still the same, a thousand faces passing by", "But none of them can light the sky"],
        "Outro": ["{city} so gentle tonight", "Missing you one more time"],
    },
    ("rap", "en"): {
        "Verse 1": ["Yeah, {city} at night, every street lit up", "Walking through the crowd with a dream I won't give up",
                    "Old shoes, big plans, I keep my head up", "Every bar I write is me climbing up"],
        "Pre-Chorus": ["Nobody gave it, had to take it myself", "Hear this beat, wake the whole city up"],
        "Chorus": ["Came up from zero, now we on the rise", "Sweat on my face, fire in my eyes",
                   "No stopping, no turning back now", "The whole world gonna know my name somehow"],
        "Verse 2": ["They used to doubt me, now they're quiet", "Every line I write got my whole heart inside it",
                    "Day ones by my side, nobody quitting", "Bass hitting hard like the life I'm living"],
        "Outro": ["{city}, tonight it's ours", "Yeah, keep going"],
    },
}

LYRICS_SCHEMA = {
    "type": "object",
    "properties": {
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "enum": SECTIONS},
                    "lines": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "lines"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["sections"],
    "additionalProperties": False,
}

LYRICS_SYSTEM = (
    "You write ORIGINAL song lyrics for AI-generated music aimed at young Vietnamese listeners. Lyrics must be "
    "catchy, easy to sing along, natural in the requested language, with a short repeatable hook in the chorus "
    "that contains the song title. Never quote, paraphrase or reference existing songs, lyrics, artists or brands. "
    "Keep lines short (under 60 characters) so they are easy to sing. Write exactly these sections in order: "
    + ", ".join(SECTIONS) + ". Verses 4 lines, Pre-Chorus 2 lines, Chorus 4 lines, Outro 2 lines."
)


def family(genre: str) -> str:
    return FAMILY.get(genre, "party")


def _template(brief: dict, lang: str) -> list[dict]:
    t = TEMPLATES[(family(brief.get("genre", "")), lang)]
    fill = {"title": brief.get("title", ""), "city": brief.get("city", "")}
    return [{"name": n, "lines": [line.format(**fill) for line in t[n]]} for n in SECTIONS]


def _claude(brief: dict, lang: str) -> list[dict]:
    import anthropic
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    prompt = (f"Language: {LANG_NAME[lang]}\nGenre: {brief.get('genre')} ({brief.get('bpm')} BPM)\n"
              f"Song title: {brief.get('title')}\nMood: {brief.get('mood')}\n"
              f"Music video setting: real streets of {brief.get('city')} ({brief.get('scene', 'night')})\n"
              f"Sound: {brief.get('music_prompt')}\n\nWrite the lyrics.")
    response = client.beta.messages.create(
        model=settings.anthropic_model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=LYRICS_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"format": {"type": "json_schema", "schema": LYRICS_SCHEMA}},
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to write lyrics")
    data = json.loads(next(b.text for b in response.content if b.type == "text"))
    by_name = {s["name"]: [l.strip()[:200] for l in s["lines"] if l.strip()][:12] for s in data["sections"]}
    if not all(by_name.get(n) for n in SECTIONS):
        raise RuntimeError("Claude lyrics missing sections")
    return [{"name": n, "lines": by_name[n]} for n in SECTIONS]


def write_lyrics(brief: dict, lang: str) -> dict:
    """{"lang", "source": "claude"|"template", "sections": [{"name", "lines"}]}"""
    if settings.anthropic_api_key:
        try:
            return {"lang": lang, "source": "claude", "sections": _claude(brief, lang)}
        except Exception:
            logger.exception("Claude lyrics failed; using the built-in template")
    return {"lang": lang, "source": "template", "sections": _template(brief, lang)}


def lyrics_text(lyrics: dict) -> str:
    return "\n\n".join(f"[{s['name']}]\n" + "\n".join(s["lines"]) for s in lyrics["sections"])


# ------------------------------------------------------------------ composition plan
# (section, seconds at a 120 s song, local styles); None = instrumental part
STRUCTURE = [
    ("Intro", 8, ["atmospheric intro", "filtered beat building"]),
    ("Verse 1", 20, ["verse", "groovy steady bass"]),
    ("Pre-Chorus", 10, ["build-up", "rising energy"]),
    ("Chorus", 20, ["big catchy chorus", "full energy", "heavy bass"]),
    ("Drop", 14, ["massive bass drop", "instrumental"]),
    ("Verse 2", 18, ["verse", "groovy steady bass"]),
    ("Chorus", 20, ["big catchy chorus", "full energy", "heavy bass"]),
    ("Outro", 10, ["outro", "energy fading out"]),
]
INSTRUMENTAL = {"Intro": "{instrumental intro}", "Drop": "{instrumental drop}"}


def genre_styles(music_prompt: str) -> list[str]:
    parts = [p.strip() for p in music_prompt.split(",")]
    return [p for p in parts if p and "instrumental" not in p.lower()][:12]


def vocal_styles(brief: dict, lang: str) -> list[str]:
    return [f"{LANG_NAME[lang]} lyrics", *VOCAL_STYLE[family(brief.get("genre", ""))]]


def durations(total_seconds: int) -> list[int]:
    scale = total_seconds / sum(s for _, s, _ in STRUCTURE)
    ms = [max(3000, int(round(s * scale * 1000))) for _, s, _ in STRUCTURE]
    ms[-1] = max(3000, ms[-1] + total_seconds * 1000 - sum(ms))
    return [min(120000, m) for m in ms]


def composition_plan(brief: dict, lyrics: dict, total_seconds: int) -> dict:
    lines = {s["name"]: s["lines"] for s in lyrics["sections"]}
    core = genre_styles(brief.get("music_prompt", ""))
    vocal = vocal_styles(brief, lyrics["lang"])
    chunks = []
    for i, ((name, _, local), dur) in enumerate(zip(STRUCTURE, durations(total_seconds))):
        body = INSTRUMENTAL.get(name) or "\n".join(lines.get(name) or ["{instrumental}"])
        styles = (core + vocal if i == 0 else core[:3] + vocal[:2]) + local
        chunks.append({"text": f"[{name}]\n{body}", "duration_ms": dur, "positive_styles": styles[:50],
                       "negative_styles": ["off-key vocals", "thin weak bass", "muffled mix"]})
    return {"chunks": chunks}


def prompt_with_lyrics(brief: dict, lyrics: dict) -> str:
    """Fallback for models without composition plans: one prompt carrying the lyrics."""
    styles = ", ".join(genre_styles(brief.get("music_prompt", "")) + vocal_styles(brief, lyrics["lang"]))
    return f"{styles}. Short instrumental intro and a heavy bass drop after the first chorus.\n\nLyrics:\n{lyrics_text(lyrics)}"
