from pathlib import Path
from celery.utils.log import get_task_logger
from app.celery_app import celery
from app.db import SessionLocal
import json
from app.models import RenderJob, Asset, ProjectBrief
from app.services.audio import analyze_audio
from app.services.renderer import DEFAULT_STYLE, render_visualizer, RenderError
from app.config import settings

logger = get_task_logger(__name__)

# Errors caused by the inputs themselves: retrying cannot fix them.
PERMANENT_ERRORS = (RenderError, ValueError, FileNotFoundError)

# Job states that still have work pending (used for recovery after a restart).
UNFINISHED_STATUSES = ("queued", "running", "retrying")


def run_render(job_id: str, final: bool = True) -> dict:
    """Render one job and record its status. Raises on failure.

    On failure the job is marked ``failed`` when ``final`` is true or the error is
    permanent; otherwise it is marked ``retrying`` so clients keep waiting.
    """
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
        title = subtitle = palette = None
        style = DEFAULT_STYLE
        pb = db.get(ProjectBrief, job.project_id)
        if pb:
            brief = json.loads(pb.brief_json or "{}")
            title = brief.get("title")
            cities = (json.loads(pb.street_json or "{}").get("cities") or [])[:4] or [brief.get("city")]
            subtitle = ", ".join(x for x in (" · ".join(c for c in cities if c), brief.get("country")) if x) or None
            style = brief.get("visual_style") or DEFAULT_STYLE
            palette = brief.get("palette")
        render_visualizer(audio.path, image.path, output, job.aspect, title=title, subtitle=subtitle,
                          style=style, palette=palette)
        job.output_path = output
        job.status = "completed"
        job.progress = 100
        if pb:
            others = (db.query(RenderJob).filter(RenderJob.project_id == job.project_id, RenderJob.id != job.id,
                                                 RenderJob.status.in_(UNFINISHED_STATUSES)).count())
            if others == 0 and pb.step == "rendering":
                pb.step = "done"   # only when every format of this request is finished
        db.commit()
        return {"status": "completed", "job_id": job_id}
    except Exception as exc:
        db.rollback()
        job = db.get(RenderJob, job_id)
        if job:
            permanent = final or isinstance(exc, PERMANENT_ERRORS)
            job.status = "failed" if permanent else "retrying"
            job.error = str(exc)[:2000]
            pb = db.get(ProjectBrief, job.project_id)
            if pb and permanent and pb.step == "rendering":
                pb.step, pb.step_error = "error", "Render: " + job.error[:500]
            db.commit()
        logger.exception("Render job %s failed", job_id)
        raise
    finally:
        db.close()


@celery.task(bind=True, name="render_visualizer", max_retries=2, default_retry_delay=30)
def render_visualizer_task(self, job_id: str):
    final = self.request.retries >= self.max_retries
    try:
        return run_render(job_id, final=final)
    except PERMANENT_ERRORS:
        raise
    except Exception as exc:
        if final:
            raise
        raise self.retry(exc=exc)


@celery.task(name="analyze_audio")
def analyze_audio_task(path: str) -> dict:
    return analyze_audio(path)
