import json
import pytest
from app.config import settings
from app.services import lyrics as ly, music


BRIEF = {"title": "Không Giới Hạn", "city": "Tokyo", "genre": "Vinahouse", "bpm": 140, "mood": "sôi động",
         "music_prompt": "Vinahouse remix at 140 BPM, heavy rolling bass, instrumental, punchy kick", "scene": "night"}


@pytest.mark.parametrize("lang", ["vi", "en"])
def test_template_lyrics_fill_title_and_city(monkeypatch, lang):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    lyr = ly.write_lyrics(BRIEF, lang)
    assert lyr["source"] == "template" and [s["name"] for s in lyr["sections"]] == ly.SECTIONS
    text = ly.lyrics_text(lyr)
    assert "Tokyo" in text and "{" not in text


def test_composition_plan_matches_song_length_and_limits(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    plan = ly.composition_plan(BRIEF, ly.write_lyrics(BRIEF, "vi"), 120)
    chunks = plan["chunks"]
    assert sum(c["duration_ms"] for c in chunks) == 120000
    assert all(3000 <= c["duration_ms"] <= 120000 and len(c["positive_styles"]) <= 50 for c in chunks)
    assert chunks[0]["text"].startswith("[Intro]") and "{instrumental" in chunks[0]["text"]
    assert "Vietnamese lyrics" in chunks[0]["positive_styles"]
    assert not any("instrumental" in s.lower() for s in chunks[1]["positive_styles"])  # sung parts stay sung
    assert any("Tokyo" in c["text"] for c in chunks)


def test_vocal_song_request_falls_back_to_lyrics_prompt(monkeypatch):
    monkeypatch.setattr(settings, "elevenlabs_api_key", "k")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    sent = []

    class R:
        def __init__(self, code, text=""): self.status_code, self.text, self.content = code, text, b"mp3"

    def fake_post(url, headers, json, timeout):
        sent.append(json)
        return R(422, '{"detail":"model not available"}') if "composition_plan" in json else R(200)

    monkeypatch.setattr(music.httpx, "post", fake_post)
    brief = dict(BRIEF, vocals="en", lyrics=ly.write_lyrics(BRIEF, "en"))
    assert music._elevenlabs(brief) == b"mp3"
    assert sent[0]["model_id"] == settings.elevenlabs_music_model and "chunks" in sent[0]["composition_plan"]
    assert sent[1]["force_instrumental"] is False and "Lyrics:" in sent[1]["prompt"]


def test_instrumental_request_unchanged(monkeypatch):
    monkeypatch.setattr(settings, "elevenlabs_api_key", "k")
    sent = []

    class R: status_code, text, content = 200, "", b"x"

    monkeypatch.setattr(music.httpx, "post", lambda url, headers, json, timeout: sent.append(json) or R())
    music._elevenlabs(dict(BRIEF, vocals="none"))
    assert sent == [{"prompt": BRIEF["music_prompt"], "music_length_ms": settings.music_length_seconds * 1000,
                     "force_instrumental": True}]


def test_permission_error_is_not_retried(monkeypatch):
    monkeypatch.setattr(settings, "elevenlabs_api_key", "k")
    sent = []

    class R: status_code, text, content = 401, "missing the permission music_generation", b""

    monkeypatch.setattr(music.httpx, "post", lambda url, headers, json, timeout: sent.append(json) or R())
    with pytest.raises(RuntimeError, match="quyền tạo nhạc"):
        music._elevenlabs(dict(BRIEF, vocals="vi", lyrics=ly.write_lyrics(BRIEF, "vi")))
    assert len(sent) == 1
