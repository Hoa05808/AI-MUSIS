import shutil
import subprocess
import pytest
from app.config import settings
from app.services import renderer, street
from app.services.street import cut_seconds, realism_score

pytestmark = pytest.mark.skipif(shutil.which(settings.ffmpeg_bin) is None, reason="FFmpeg not installed")


@pytest.fixture(scope="module")
def media(tmp_path_factory):
    d = tmp_path_factory.mktemp("media")
    audio = d / "a.wav"
    subprocess.run([settings.ffmpeg_bin, "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=60:duration=3,volume=4", str(audio)], check=True)
    bg = d / "bg.mp4"
    street._demo_clip(bg, False, "night")
    return d, audio, bg


@pytest.mark.parametrize("style", ["none", "ring", "player", "line"])
def test_new_styles_render(media, style, monkeypatch):
    d, audio, bg = media
    monkeypatch.setattr(settings, "storage_dir", str(d / "storage"))
    out = d / f"{style}.mp4"
    renderer.render_visualizer(str(audio), str(bg), str(out), "16:9", title="Thử Nghiệm", subtitle="Seoul, Hàn Quốc",
                               style=style)
    probe = subprocess.run([settings.ffprobe_bin, "-v", "error", "-show_entries", "stream=width,height:format=duration",
                            "-of", "default=nw=1", str(out)], capture_output=True, text=True).stdout
    assert "width=1920" in probe and "height=1080" in probe
    dur = float([l for l in probe.splitlines() if l.startswith("duration=")][0].split("=")[1])
    assert 2.5 < dur < 3.5


def test_scene_cuts_follow_the_beat():
    assert cut_seconds(120) == pytest.approx(8.0)       # 4 bars of 4 beats at 120 BPM
    assert cut_seconds(132) == pytest.approx(4 * 4 * 60 / 132)
    assert 4 <= cut_seconds(70) <= 10                  # slow songs are halved to stay under 10 s


def test_realism_rejects_animation_from_any_source():
    base = {"duration": 20, "files": [{"link": "x", "width": 1920, "height": 1080, "fps": 30}]}
    real = dict(base, text="https://pixabay.com/videos/city-street-night-traffic-123/ city, street, traffic")
    cgi = dict(base, text="https://pixabay.com/videos/city-3d-animation-456/ 3d, animation")
    assert realism_score(real, False) > 0
    assert realism_score(cgi, False) == float("-inf")


def test_pixabay_search_is_cached_for_24h(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "pixabay_api_key", "test-key")
    calls = []

    class Resp:
        def raise_for_status(self): pass
        def json(self): return {"hits": [{"id": 1, "pageURL": "https://pixabay.com/videos/city-street-1/", "tags": "street",
                                           "duration": 20, "user": "u",
                                           "videos": {"large": {"url": "http://x/1.mp4", "width": 1920, "height": 1080}}}]}

    monkeypatch.setattr(street.httpx, "get", lambda *a, **k: calls.append(k["params"]) or Resp())
    first = street._search_pixabay("Tokyo street", False)
    second = street._search_pixabay("Tokyo street", False)
    assert len(calls) == 1 and first == second and first[0]["source"] == "pixabay"
    assert not any("test-key" in p.read_text() for p in tmp_path.rglob("*.json"))  # key never written to disk


def test_clips_must_show_the_briefs_city():
    base = {"duration": 20, "files": [{"link": "x", "width": 1920, "height": 1080, "fps": 30}]}
    tokyo = dict(base, text="https://pixabay.com/videos/id-1/ japan, street, tokyo, city, night")
    moscow = dict(base, text="https://pixabay.com/videos/id-2/ moscow, kremlin, river, city")
    bokeh = dict(base, text="https://pixabay.com/videos/id-3/ tokyo, bokeh, lights, night")
    assert realism_score(tokyo, False, "Tokyo") > 0
    assert realism_score(moscow, False, "Tokyo") == float("-inf")
    assert realism_score(bokeh, False, "Tokyo") == float("-inf")
    assert street._other_city("seoul, myeongdong, tokyo-style street", "Tokyo")


def test_montage_covers_song_and_continues_in_same_country(monkeypatch):
    def fake_pick(brief, portrait, count, city=None, search=None, exclude=None):
        stock = {"London": 3, "Manchester": 20}.get(city, 0)     # London runs out after 3 clips
        return [{"id": f"{city}-{i}", "duration": 20, "city": city} for i in range(min(count, stock))]

    monkeypatch.setattr(street, "pick_clips", fake_pick)
    clips = street.fill_clips({"city": "London", "country": "Anh"}, False, 120, 7.5)
    ids = [c["id"] for c in clips]
    assert len(ids) == len(set(ids))                              # no clip repeats
    assert [c["city"] for c in clips[:3]] == ["London"] * 3 and clips[3]["city"] == "Manchester"
    assert sum(street.segment_length(c, 7.5) for c in clips) >= 120


def test_same_country_city_order():
    from app.services.catalog import same_country_cities
    assert same_country_cities("Kyoto", "Nhật Bản")[0] == ("Kyoto", "Kyoto")
    assert ("Osaka", "Osaka") in same_country_cities("Kyoto", "Nhật Bản")
    assert same_country_cities("Nowhere", "Không rõ") == [("Nowhere", "Nowhere")]
