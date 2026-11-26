import json, mimetypes, uuid
from pathlib import Path
from fastapi import FastAPI, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db import Base, engine, get_db
from app.models import Project, Asset, RenderJob, Analysis
from app.schemas import ProjectCreate, RenderCreate
from app.security import require_api_key
from app.config import settings
from app.services.audio import analyze_audio
from app.services.jobs import enqueue_render

if settings.app_env.lower() == "production":
    if settings.api_key.startswith("change-this") or settings.api_key.startswith("REPLACE_") or len(settings.api_key) < 32:
        raise RuntimeError("Set a unique API_KEY of at least 32 characters before production startup")

Base.metadata.create_all(bind=engine)
app = FastAPI(title=settings.app_name, version="0.2.0-cloud-foundation",
              description="Server-ready MVP foundation for AI music visualizer production")

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok", "app": settings.app_name, "version": "0.2.0-cloud-foundation"}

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

@app.post("/api/projects/{project_id}/assets", dependencies=[Depends(require_api_key)])
async def upload_asset(project_id: str, kind: str, file: UploadFile = File(...),
                       db: Session = Depends(get_db)):
    if kind not in {"audio", "image"}:
        raise HTTPException(400, "kind must be audio or image")
    project = db.get(Project, project_id)
    if not project: raise HTTPException(404, "Project not found")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "Upload exceeds configured limit")
    suffix = Path(file.filename or "").suffix.lower()
    allowed = {".mp3", ".wav", ".m4a", ".flac", ".ogg"} if kind == "audio" else {".png", ".jpg", ".jpeg", ".webp"}
    if suffix not in allowed: raise HTTPException(415, "Unsupported file extension")
    asset_id = str(uuid.uuid4())
    folder = Path(settings.storage_dir) / kind / project_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{asset_id}{suffix}"
    path.write_bytes(data)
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
    try: result = analyze_audio(asset.path)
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
    if audio.kind != "audio" or image.kind != "image":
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

@app.get("/", include_in_schema=False)
def root():
    return {"message": "AI Music Studio API", "docs": "/docs"}
