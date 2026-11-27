import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from app.config import settings
from app.db import SessionLocal
from app.models import RenderJob
from app.services.audio import analyze_audio
from app.tasks import UNFINISHED_STATUSES, analyze_audio_task, render_visualizer_task, run_render

logger = logging.getLogger(__name__)

_executor: ThreadPoolExecutor | None = None
_executor_lock = threading.Lock()
_backend: str | None = None


def _redis_available() -> bool:
    try:
        import redis
        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        client.ping()
        return True
    except Exception:
        return False


def celery_worker_count() -> int:
    """Number of Celery workers that answer a ping within one second (0 if none or no broker)."""
    try:
        from app.celery_app import celery
        return len(celery.control.ping(timeout=1.0) or [])
    except Exception:
        return 0


def render_backend() -> str:
    """Resolve RENDER_BACKEND: 'celery', 'local', or 'auto'.

    'auto' picks Celery only when Redis answers AND at least one worker is running;
    otherwise jobs would sit in the queue with nobody to process them.
    """
    global _backend
    if _backend is None:
        choice = settings.render_backend.lower()
        if choice not in {"celery", "local", "auto"}:
            raise RuntimeError("RENDER_BACKEND must be celery, local or auto")
        if choice == "auto":
            choice = "celery" if _redis_available() and celery_worker_count() > 0 else "local"
        logger.info("Render backend: %s", choice)
        _backend = choice
    return _backend


def _local_executor() -> ThreadPoolExecutor:
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=max(1, settings.render_concurrency),
                                           thread_name_prefix="render")
        return _executor


def _run_local(job_id: str):
    try:
        run_render(job_id)
    except Exception:
        pass  # run_render already marked the job failed and logged it


def enqueue_render(job_id: str):
    """Queue a render job: Redis/Celery worker in the cloud, in-process thread on a single machine."""
    if render_backend() == "celery":
        return render_visualizer_task.delay(job_id)
    return _local_executor().submit(_run_local, job_id)


def recover_unfinished_jobs() -> int:
    """Local backend only: re-queue jobs left unfinished when the API process stopped.

    With Celery the jobs survive in Redis (acks_late), so nothing needs to be done.
    Assumes a single API process (do not run uvicorn --workers N with the local backend).
    """
    if render_backend() != "local":
        return 0
    db = SessionLocal()
    try:
        ids = [job_id for (job_id,) in
               db.query(RenderJob.id).filter(RenderJob.status.in_(UNFINISHED_STATUSES)).all()]
    finally:
        db.close()
    for job_id in ids:
        enqueue_render(job_id)
    if ids:
        logger.info("Re-queued %d unfinished render job(s)", len(ids))
    return len(ids)


def run_analysis(path: str) -> dict:
    """Analyze audio on the Celery worker in the cloud (keeps CPU off the API), inline locally."""
    if render_backend() == "celery":
        result = analyze_audio_task.delay(path)
        try:
            return result.get(timeout=settings.analysis_timeout_seconds)
        except Exception:
            result.revoke()
            raise
    return analyze_audio(path)


def queue_status() -> dict:
    backend = render_backend()
    if backend == "local":
        return {"render_backend": "local"}
    redis_ok = _redis_available()
    return {"render_backend": "celery", "redis": "ok" if redis_ok else "unavailable",
            "workers": celery_worker_count() if redis_ok else 0}
