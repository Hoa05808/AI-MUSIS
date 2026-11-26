import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from app.config import settings
from app.tasks import render_visualizer_task, run_render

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


def render_backend() -> str:
    """Resolve RENDER_BACKEND: 'celery', 'local', or 'auto' (Celery if Redis answers, else local)."""
    global _backend
    if _backend is None:
        choice = settings.render_backend.lower()
        if choice not in {"celery", "local", "auto"}:
            raise RuntimeError("RENDER_BACKEND must be celery, local or auto")
        if choice == "auto":
            choice = "celery" if _redis_available() else "local"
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
