from pathlib import Path
from celery.utils.log import get_task_logger
from app.celery_app import celery
from app.db import SessionLocal
from app.models import RenderJob, Asset
from app.services.renderer import render_visualizer
from app.config import settings

logger = get_task_logger(__name__)


def run_render(job_id: str) -> dict:
    """Render one job and record its status. Raises on failure (job is marked failed first)."""
    db = SessionLocal()
    try:
        job = db.get(RenderJob, job_id)
        if not job:
            logger.warning("Render job %s not found", job_id)
            return {"status": "missing", "job_id": job_id}
        if job.status == "completed":
            return {"status": "completed", "job_id": job_id}
        job.status = "running"
        job.progress = 10
        job.error = None
        db.commit()
        audio = db.get(Asset, job.audio_asset_id)
        image = db.get(Asset, job.image_asset_id)
        if not audio or not image:
            raise ValueError("Audio or image asset not found")
        out_dir = Path(settings.storage_dir) / "renders"
        out_dir.mkdir(parents=True, exist_ok=True)
        output = str(out_dir / f"{job.id}.mp4")
        job.progress = 30
        db.commit()
        render_visualizer(audio.path, image.path, output, job.aspect)
        job.output_path = output
        job.status = "completed"
        job.progress = 100
        db.commit()
        return {"status": "completed", "job_id": job_id}
    except Exception as exc:
        db.rollback()
        job = db.get(RenderJob, job_id)
        if job:
            job.status = "failed"
            job.error = str(exc)[:2000]
            db.commit()
        logger.exception("Render job %s failed", job_id)
        raise
    finally:
        db.close()


@celery.task(bind=True, name="render_visualizer", max_retries=2, default_retry_delay=30)
def render_visualizer_task(self, job_id: str):
    try:
        return run_render(job_id)
    except Exception as exc:
        raise self.retry(exc=exc)
