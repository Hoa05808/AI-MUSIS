from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from app import tasks
from app.config import settings
from app.db import SessionLocal
from app.main import app
from app.models import Asset, Project, RenderJob
from app.services import jobs
from app.services.renderer import RenderError

H = {"X-API-Key": settings.api_key}


def _make_job(status="queued") -> str:
    db = SessionLocal()
    try:
        project = Project(name="job test")
        db.add(project); db.flush()
        audio = Asset(project_id=project.id, kind="audio", filename="a.wav", path="a.wav", mime_type="audio/wav")
        image = Asset(project_id=project.id, kind="image", filename="i.png", path="i.png", mime_type="image/png")
        db.add_all([audio, image]); db.flush()
        job = RenderJob(project_id=project.id, audio_asset_id=audio.id, image_asset_id=image.id, status=status)
        db.add(job); db.commit()
        return job.id
    finally:
        db.close()


def _status(job_id: str) -> str:
    db = SessionLocal()
    try:
        return db.get(RenderJob, job_id).status
    finally:
        db.close()


def test_transient_error_marks_retrying_until_final(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    monkeypatch.setattr(tasks, "render_visualizer", lambda *a, **k: (_ for _ in ()).throw(OSError("disk busy")))
    job_id = _make_job()
    with pytest.raises(OSError):
        tasks.run_render(job_id, final=False)
    assert _status(job_id) == "retrying"
    with pytest.raises(OSError):
        tasks.run_render(job_id, final=True)
    assert _status(job_id) == "failed"


def test_permanent_error_fails_immediately(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    monkeypatch.setattr(tasks, "render_visualizer", lambda *a, **k: (_ for _ in ()).throw(RenderError("bad input")))
    job_id = _make_job()
    with pytest.raises(RenderError):
        tasks.run_render(job_id, final=False)
    assert _status(job_id) == "failed"


def test_local_backend_requeues_unfinished_jobs(monkeypatch):
    monkeypatch.setattr(jobs, "_backend", "local")
    queued, running, done = _make_job("queued"), _make_job("running"), _make_job("completed")
    requeued = []
    monkeypatch.setattr(jobs, "enqueue_render", requeued.append)
    jobs.recover_unfinished_jobs()
    assert queued in requeued and running in requeued and done not in requeued


def test_auto_backend_needs_a_worker(monkeypatch):
    monkeypatch.setattr(jobs, "_backend", None)
    monkeypatch.setattr(settings, "render_backend", "auto")
    monkeypatch.setattr(jobs, "_redis_available", lambda: True)
    monkeypatch.setattr(jobs, "celery_worker_count", lambda: 0)
    assert jobs.render_backend() == "local"


def test_upload_over_limit_is_rejected_and_not_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "upload test"}, headers=H).json()
    url = f"/api/projects/{project['id']}/assets?kind=audio"

    too_big = b"\0" * (1024 * 1024 + 1)  # passes the Content-Length pre-check, caught while streaming
    r = client.post(url, files={"file": ("big.wav", too_big)}, headers=H)
    assert r.status_code == 413
    assert not list(Path(tmp_path).rglob("*.wav"))

    r = client.post(url, files={"file": ("ok.wav", b"\0" * 1024)}, headers=H)
    assert r.status_code == 200


def test_declared_oversize_rejected_before_reading_body(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    r = TestClient(app).post("/api/projects/x/assets?kind=audio", headers={**H, "Content-Length": str(10 * 1024 * 1024)},
                             content=b"")
    assert r.status_code == 413


def test_health_reports_queue(monkeypatch):
    monkeypatch.setattr(jobs, "_backend", "celery")
    monkeypatch.setattr(jobs, "_redis_available", lambda: False)
    r = TestClient(app).get("/health")
    assert r.status_code == 503 and r.json()["redis"] == "unavailable"

    monkeypatch.setattr(jobs, "_redis_available", lambda: True)
    monkeypatch.setattr(jobs, "celery_worker_count", lambda: 0)
    r = TestClient(app).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "degraded"
