import shutil
import subprocess
import time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.config import settings
from app.services import jobs

pytestmark = pytest.mark.skipif(shutil.which(settings.ffmpeg_bin) is None, reason="FFmpeg not installed")


def test_render_local_backend(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "_backend", "local")
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path / "storage"))
    audio, image = tmp_path / "a.wav", tmp_path / "i.png"
    subprocess.run([settings.ffmpeg_bin, "-loglevel", "error", "-y", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=2", str(audio)], check=True)
    subprocess.run([settings.ffmpeg_bin, "-loglevel", "error", "-y", "-f", "lavfi",
                    "-i", "color=c=blue:s=320x180", "-frames:v", "1", str(image)], check=True)

    client = TestClient(app)
    h = {"X-API-Key": settings.api_key}
    project = client.post("/api/projects", json={"name": "render test"}, headers=h).json()
    with audio.open("rb") as f:
        a = client.post(f"/api/projects/{project['id']}/assets?kind=audio", files={"file": ("a.wav", f)}, headers=h).json()
    with image.open("rb") as f:
        i = client.post(f"/api/projects/{project['id']}/assets?kind=image", files={"file": ("i.png", f)}, headers=h).json()

    job = client.post("/api/render-jobs", headers=h, json={
        "project_id": project["id"], "audio_asset_id": a["id"], "image_asset_id": i["id"], "aspect": "9:16"}).json()

    deadline = time.time() + 120
    status = {}
    while time.time() < deadline:
        status = client.get(f"/api/render-jobs/{job['id']}", headers=h).json()
        if status["status"] in {"completed", "failed"}:
            break
        time.sleep(0.5)
    assert status["status"] == "completed", status.get("error")

    video = client.get(status["download_url"], headers=h)
    assert video.status_code == 200
    assert len(video.content) > 1000
