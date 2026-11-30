from typing import Literal
import json, logging, mimetypes, uuid
from contextlib import asynccontextmanager
from pathlib import Path
from celery.exceptions import TimeoutError as CeleryTimeoutError
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db import Base, engine, get_db
from app.models import Project, Asset, RenderJob, Analysis
from app.schemas import AutoRunCreate, StudioMusic, ProjectCreate, RenderCreate, StudioCreate, StudioRender
from app.security import require_api_key
from app.config import settings
from app.services import pipeline
from app.services.jobs import enqueue_render, queue_status, recover_unfinished_jobs, run_analysis
from app.services.trends import fetch_trends

logger = logging.getLogger(__name__)

if settings.app_env.lower() == "production":
    if settings.api_key.startswith("change-this") or settings.api_key.startswith("REPLACE_") or len(settings.api_key) < 32:
        raise RuntimeError("Set a unique API_KEY of at least 32 characters before production startup")

Base.metadata.create_all(bind=engine)

UPLOAD_CHUNK = 1024 * 1024
# Multipart framing overhead allowed on top of MAX_UPLOAD_MB when checking Content-Length.
UPLOAD_OVERHEAD = 1024 * 1024
VERSION = "0.3.0-ai-studio"
ALLOWED_UPLOADS = {
    "audio": {".mp3", ".wav", ".m4a", ".flac", ".ogg"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".mov", ".webm"},
}


def _upload_limit() -> int:
    return settings.max_upload_mb * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        recover_unfinished_jobs()
    except Exception:
        logger.exception("Could not re-queue unfinished render jobs")
    if settings.app_env != "test":
        from app.services import telegram
        telegram.start()
    yield
    if settings.app_env != "test":
        from app.services import telegram
        telegram.stop()
        pipeline.shutdown.set()


app = FastAPI(title=settings.app_name, version=VERSION, lifespan=lifespan,
              description="Server-ready MVP foundation for AI music visualizer production")


@app.middleware("http")
async def reject_oversized_uploads(request: Request, call_next):
    # Refuse before the body is read when the client declares a size above the limit.
    length = request.headers.get("content-length")
    if request.method == "POST" and length and length.isdigit() \
            and int(length) > _upload_limit() + UPLOAD_OVERHEAD:
        return JSONResponse({"detail": "Upload exceeds configured limit"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    body = {"status": "ok", "database": "ok", "app": settings.app_name, "version": VERSION}
    body.update(queue_status())
    if body.get("redis") == "unavailable":
        body["status"] = "error"
        return JSONResponse(body, status_code=503)
    if body.get("render_backend") == "celery" and body.get("workers", 0) == 0:
        body["status"] = "degraded"  # API works, but renders will wait until a worker starts
    return body

@app.post("/api/projects", dependencies=[Depends(require_api_key)])
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    obj = Project(name=data.name, genre=data.genre, description=data.description)
    db.add(obj); db.commit(); db.refresh(obj)
    return {"id": obj.id, "name": obj.name, "genre": obj.genre, "status": obj.status}

@app.get("/api/projects", dependencies=[Depends(require_api_key)])
def list_projects(db: Session = Depends(get_db)):
    return [{"id": p.id, "name": p.name, "genre": p.genre, "status": p.status}
            for p in db.query(Project).order_by(Project.created_at.desc()).all()]

@app.get("/api/projects/{project_id}/assets", dependencies=[Depends(require_api_key)])
def list_project_assets(project_id: str, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    assets = db.query(Asset).filter(Asset.project_id == project_id).order_by(Asset.created_at.desc()).all()
    return [{"id": a.id, "kind": a.kind, "filename": a.filename,
             "license_status": a.license_status, "created_at": a.created_at.isoformat()}
            for a in assets]

# Sync handler on purpose: FastAPI runs it in a worker thread, so copying a large file
# never blocks the event loop. The file is copied in chunks, never held in RAM.
@app.post("/api/projects/{project_id}/assets", dependencies=[Depends(require_api_key)])
def upload_asset(project_id: str, kind: str, file: UploadFile = File(...),
                 db: Session = Depends(get_db)):
    if kind not in ALLOWED_UPLOADS:
        raise HTTPException(400, "kind must be audio, image or video")
    project = db.get(Project, project_id)
    if not project: raise HTTPException(404, "Project not found")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_UPLOADS[kind]: raise HTTPException(415, "Unsupported file extension")
    asset_id = str(uuid.uuid4())
    folder = Path(settings.storage_dir) / kind / project_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{asset_id}{suffix}"
    limit, written = _upload_limit(), 0
    try:
        with path.open("wb") as out:
            while chunk := file.file.read(UPLOAD_CHUNK):
                written += len(chunk)
                if written > limit:
                    raise HTTPException(413, "Upload exceeds configured limit")
                out.write(chunk)
        if written == 0:
            raise HTTPException(400, "Uploaded file is empty")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    obj = Asset(id=asset_id, project_id=project_id, kind=kind,
                filename=file.filename or path.name, path=str(path),
                mime_type=file.content_type or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
    db.add(obj); db.commit(); db.refresh(obj)
    return {"id": obj.id, "kind": obj.kind, "filename": obj.filename,
            "license_status": obj.license_status}

@app.post("/api/assets/{asset_id}/analyze", dependencies=[Depends(require_api_key)])
def analyze_asset(asset_id: str, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if not asset or asset.kind != "audio": raise HTTPException(404, "Audio asset not found")
    try: result = run_analysis(asset.path)
    except CeleryTimeoutError: raise HTTPException(504, "Audio analysis timed out; the worker may be busy rendering")
    except Exception as exc: raise HTTPException(422, f"Audio analysis failed: {exc}")
    record = Analysis(asset_id=asset.id, duration_seconds=result["duration_seconds"],
                      bpm=result["bpm"], analysis_json=json.dumps(result))
    db.add(record); db.commit()
    return result

@app.post("/api/render-jobs", dependencies=[Depends(require_api_key)])
def create_render(data: RenderCreate, db: Session = Depends(get_db)):
    project = db.get(Project, data.project_id)
    audio = db.get(Asset, data.audio_asset_id)
    image = db.get(Asset, data.image_asset_id)
    if not project or not audio or not image: raise HTTPException(404, "Project or assets not found")
    if audio.project_id != project.id or image.project_id != project.id:
        raise HTTPException(400, "Assets must belong to the selected project")
    if audio.kind != "audio" or image.kind not in {"image", "video"}:
        raise HTTPException(400, "Incorrect asset types")
    job = RenderJob(project_id=project.id, audio_asset_id=audio.id,
                    image_asset_id=image.id, aspect=data.aspect)
    db.add(job); db.commit(); db.refresh(job)
    enqueue_render(job.id)
    return {"id": job.id, "status": job.status}

@app.get("/api/render-jobs/{job_id}", dependencies=[Depends(require_api_key)])
def get_render(job_id: str, db: Session = Depends(get_db)):
    job = db.get(RenderJob, job_id)
    if not job: raise HTTPException(404, "Render job not found")
    return {"id": job.id, "status": job.status, "progress": job.progress,
            "error": job.error, "download_url": f"/api/render-jobs/{job.id}/download" if job.status == "completed" else None}

@app.get("/api/render-jobs/{job_id}/download", dependencies=[Depends(require_api_key)])
def download_render(job_id: str, db: Session = Depends(get_db)):
    job = db.get(RenderJob, job_id)
    if not job or job.status != "completed" or not job.output_path:
        raise HTTPException(404, "Rendered file not available")
    return FileResponse(job.output_path, media_type="video/mp4",
                        filename=f"music-studio-{job.id}.mp4")

# ---------------- AI studio: 4-step pipeline ----------------
def _step(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except pipeline.StepError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:
        logger.exception("Studio step failed")
        raise HTTPException(502, f"{type(exc).__name__}: {str(exc)[:500]}")

def _state_or_404(project_id: str):
    st = pipeline.state(project_id)
    if not st: raise HTTPException(404, "Studio project not found")
    return st

@app.get("/api/studio/providers", dependencies=[Depends(require_api_key)])
def studio_providers():
    return pipeline.providers()

@app.get("/api/studio/options", dependencies=[Depends(require_api_key)])
def studio_options():
    return pipeline.options()

@app.get("/api/studio/trends", dependencies=[Depends(require_api_key)])
def studio_trends(region: str | None = None, genre: str | None = None):
    return _step(fetch_trends, region, genre)

@app.post("/api/studio/projects", dependencies=[Depends(require_api_key)])
def studio_create(data: StudioCreate):
    return _state_or_404(_step(pipeline.create_from_trends, data.region, False, data.genre, data.style))

@app.get("/api/studio/projects/{project_id}", dependencies=[Depends(require_api_key)])
def studio_state(project_id: str):
    return _state_or_404(project_id)

@app.post("/api/studio/projects/{project_id}/redo", dependencies=[Depends(require_api_key)])
def studio_redo(project_id: str, step: Literal["music", "street", "render"]):
    """Same as Telegram "Sửa lại": redo one step in the background, render, send for review."""
    _state_or_404(project_id)
    pipeline.redo(project_id, step)
    return pipeline.active()

@app.post("/api/studio/projects/{project_id}/telegram", dependencies=[Depends(require_api_key)])
def studio_send_telegram(project_id: str):
    from app.services import telegram
    if not telegram.enabled() or not telegram.owner_chat():
        raise HTTPException(400, "Telegram chưa cấu hình (token + /start)")
    _state_or_404(project_id)
    telegram.send_review_async(project_id)
    return {"sending": project_id}

@app.get("/api/studio/active", dependencies=[Depends(require_api_key)])
def studio_active():
    """What the automatic / Telegram pipeline is working on, so the Desktop can follow it."""
    return pipeline.active()

@app.delete("/api/studio/projects/{project_id}", dependencies=[Depends(require_api_key)])
def studio_delete(project_id: str):
    if not _step(pipeline.delete_project, project_id):
        raise HTTPException(404, "Project not found")
    return {"deleted": project_id}

@app.post("/api/studio/projects/{project_id}/music", dependencies=[Depends(require_api_key)])
def studio_music(project_id: str, data: StudioMusic | None = None):
    data = data or StudioMusic()
    _step(pipeline.make_music, project_id, data.vocals, data.new_lyrics)
    return _state_or_404(project_id)

@app.post("/api/studio/projects/{project_id}/street", dependencies=[Depends(require_api_key)])
def studio_street(project_id: str, data: StudioRender, new_city: bool = False):
    _step(pipeline.make_street, project_id, data.aspect, new_city)
    return _state_or_404(project_id)

@app.post("/api/studio/projects/{project_id}/render", dependencies=[Depends(require_api_key)])
def studio_render(project_id: str, data: StudioRender):
    _step(pipeline.start_render, project_id, data.aspect, data.style)
    return _state_or_404(project_id)

@app.post("/api/studio/auto", dependencies=[Depends(require_api_key)])
def studio_auto(data: AutoRunCreate):
    """Runs all 4 steps without intervention; poll GET /api/studio/projects/{id} for progress."""
    return _state_or_404(_step(pipeline.run_auto, data.region, data.aspect, data.genre, data.style, data.vocals))

@app.get("/api/assets/{asset_id}/file", dependencies=[Depends(require_api_key)])
def asset_file(asset_id: str, db: Session = Depends(get_db)):
    asset = db.get(Asset, asset_id)
    if not asset or not Path(asset.path).exists(): raise HTTPException(404, "Asset not found")
    return FileResponse(asset.path, media_type=asset.mime_type, filename=asset.filename)

@app.get("/", include_in_schema=False)
def root():
    return {"message": "AI Music Studio API", "docs": "/docs"}
