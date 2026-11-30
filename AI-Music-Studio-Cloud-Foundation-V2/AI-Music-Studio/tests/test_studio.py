import shutil
import time
import pytest
from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
from app.services import jobs
from app.services.brief import make_brief
from app.services.catalog import GENRE_NAMES, detect_genre
from app.services.trends import fetch_trends

H = {"X-API-Key": settings.api_key}


def test_detect_genre_from_titles():
    assert detect_genre(["Nonstop Vinahouse remix", "DJ bass cực căng"]) == "Vinahouse"
    assert detect_genre(["Lofi chill học bài"]) == "Lofi Chill"
    assert detect_genre(["something unrelated"]) == "V-Pop"


def test_trends_rank_our_genres_and_pick_hottest(monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", "")
    t = fetch_trends("VN")
    assert {g["genre"] for g in t["genre_scores"]} == set(GENRE_NAMES)
    assert t["selected_genre"] == t["genre_scores"][0]["genre"]  # hottest = most views
    chosen = fetch_trends("VN", "Lofi Chill")
    assert chosen["selected_genre"] == "Lofi Chill" and chosen["mode"] == "chosen"


def test_brief_keeps_trend_genre_and_bass(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    brief = make_brief(fetch_trends("VN", "Rap / Hip-hop"), used_cities=set())
    assert brief["genre"] == "Rap / Hip-hop"
    assert "bass" in brief["music_prompt"].lower() and len(brief["palette"]) == 4


@pytest.mark.skipif(shutil.which(settings.ffmpeg_bin) is None, reason="FFmpeg not installed")
def test_auto_pipeline_demo_mode(monkeypatch, tmp_path):
    # No provider keys -> every step uses its free demo fallback.
    for key in ("youtube_api_key", "anthropic_api_key", "elevenlabs_api_key", "pexels_api_key"):
        monkeypatch.setattr(settings, key, "")
    monkeypatch.setattr(settings, "demo_music_seconds", 5)
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(jobs, "_backend", "local")
    client = TestClient(app)

    assert client.get("/api/studio/providers", headers=H).json()["music"] == "demo"
    st = client.post("/api/studio/auto", headers=H, json={"region": "VN", "aspect": "both", "genre": "Vinahouse", "style": "mirror"}).json()
    pid = st["project"]["id"]
    assert st["brief"]["city"] and st["brief"]["title"]
    assert st["brief"]["genre"] == "Vinahouse" and st["brief"]["visual_style"] == "mirror"

    deadline = time.time() + 180
    while time.time() < deadline:
        st = client.get(f"/api/studio/projects/{pid}", headers=H).json()
        if st["step"] in {"done", "error"}:
            break
        time.sleep(0.5)
    assert st["step"] == "done", st.get("error") or st.get("render")
    # "both" = one 16:9 (YouTube) and one 9:16 (TikTok/Shorts/Reels) video, each with its own street footage
    assert sorted(r["aspect"] for r in st["renders"]) == ["16:9", "9:16"]
    assert all(r["status"] == "completed" for r in st["renders"])
    assert sorted(st["street"]["aspects"]) == ["16:9", "9:16"]
    video = client.get(st["render"]["download_url"], headers=H)
    assert video.status_code == 200 and len(video.content) > 10000

    # Re-rolling the street picks a different city than the one used.
    first_city = st["brief"]["city"]
    st2 = client.post(f"/api/studio/projects/{pid}/street?new_city=true", headers=H, json={"aspect": "9:16"}).json()
    assert st2["brief"]["city"] != first_city


def test_delete_studio_project_removes_rows_and_files(monkeypatch):
    from pathlib import Path
    from app.db import SessionLocal
    from app.models import Asset, Project, ProjectBrief, RenderJob
    monkeypatch.setattr(settings, "youtube_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    c = TestClient(app)
    pid = c.post("/api/studio/projects", json={"region": "VN"}, headers=H).json()["project"]["id"]
    f = Path(settings.storage_dir) / "audio" / pid / "x.mp3"
    f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b"x")
    db = SessionLocal()
    a = Asset(project_id=pid, kind="audio", filename="x.mp3", path=str(f), mime_type="audio/mpeg")
    db.add(a); db.commit()
    job = RenderJob(project_id=pid, audio_asset_id=a.id, image_asset_id=a.id, status="running")
    db.add(job); db.commit(); jid = job.id; db.close()

    assert c.delete(f"/api/studio/projects/{pid}", headers=H).status_code == 400  # render still running
    db = SessionLocal(); db.get(RenderJob, jid).status = "completed"; db.commit(); db.close()

    assert c.delete(f"/api/studio/projects/{pid}", headers=H).json() == {"deleted": pid}
    db = SessionLocal()
    assert db.get(Project, pid) is None and db.get(ProjectBrief, pid) is None
    assert db.query(Asset).filter(Asset.project_id == pid).count() == 0
    db.close()
    assert not f.exists() and not f.parent.exists()
    assert c.delete(f"/api/studio/projects/{pid}", headers=H).status_code == 404


def test_titles_never_repeat_even_with_one_hot_genre():
    from app.services.brief import new_title
    used = set()
    for _ in range(40):
        t = new_title("EDM", "Bangkok", used)
        assert t not in used
        used.add(t)
