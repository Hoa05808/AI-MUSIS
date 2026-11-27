"""The 4-step AI studio pipeline.

1. trends -> brief -> project   2. music   3. street footage   4. render (then the user reviews)

Each step can be called on its own (Desktop buttons) or chained by run_auto() for hands-off runs.
"""
import json
import logging
import mimetypes
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app.config import settings
from app.db import SessionLocal
from app.models import Asset, Project, ProjectBrief, RenderJob
from app.services.brief import make_brief
from app.services.catalog import CITIES, GENRE_NAMES, pick_city
from app.services.renderer import DEFAULT_STYLE, STYLES
from app.services.music import generate_music
from app.services.street import fetch_street_clip
from app.services.trends import fetch_trends

logger = logging.getLogger(__name__)

_pipeline_executor: ThreadPoolExecutor | None = None
_lock = threading.Lock()


class StepError(RuntimeError):
    pass


def providers() -> dict:
    """Which steps use a real service and which fall back to the free demo."""
    return {
        "trends": "youtube" if settings.youtube_api_key else "demo",
        "brief": "claude" if settings.anthropic_api_key else "demo",
        "music": "elevenlabs" if settings.elevenlabs_api_key else "demo",
        "street": "+".join(n for n, k in (("pexels", settings.pexels_api_key),
                                          ("pixabay", settings.pixabay_api_key)) if k) or "demo",
    }


def _used_cities(db) -> set[str]:
    return {c for (c,) in db.query(ProjectBrief.city).filter(ProjectBrief.city.isnot(None)).all()}


def _add_asset(db, project_id: str, kind: str, path: Path, filename: str) -> Asset:
    asset = Asset(id=path.stem, project_id=project_id, kind=kind, filename=filename, path=str(path),
                  mime_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
                  license_status="ai_generated" if kind == "audio" else "stock_licensed")
    db.add(asset)
    return asset


ASPECTS = ("16:9", "9:16")


def aspects_for(aspect: str) -> list[str]:
    """'both' -> both formats (YouTube 16:9 + TikTok/Shorts/Reels 9:16)."""
    return list(ASPECTS) if aspect == "both" else [aspect if aspect in ASPECTS else "16:9"]


def _tag(aspect: str) -> str:
    return f"[{aspect.replace(':', 'x')}]"


def _summary(jobs: list[RenderJob]) -> dict | None:
    """One combined render status for clients that track a single job (all must finish)."""
    if not jobs:
        return None
    statuses = [j.status for j in jobs]
    if "failed" in statuses:
        status = "failed"
    elif all(s == "completed" for s in statuses):
        status = "completed"
    elif "running" in statuses or "completed" in statuses:
        status = "running"
    elif "retrying" in statuses:
        status = "retrying"
    else:
        status = "queued"
    first = jobs[0]
    return {"id": first.id, "status": status, "progress": int(sum(j.progress for j in jobs) / len(jobs)),
            "error": next((j.error for j in jobs if j.error), None),
            "download_url": f"/api/render-jobs/{first.id}/download" if first.status == "completed" else None}


def _get(db, project_id: str) -> tuple[Project, ProjectBrief]:
    project = db.get(Project, project_id)
    pb = db.get(ProjectBrief, project_id)
    if not project or not pb:
        raise StepError("Dự án không có bản định hướng AI (hãy tạo bằng bước 1)")
    return project, pb


def state(project_id: str) -> dict | None:
    db = SessionLocal()
    try:
        pb = db.get(ProjectBrief, project_id)
        project = db.get(Project, project_id)
        if not pb or not project:
            return None
        latest: dict[str, RenderJob] = {}
        newest = None
        for j in (db.query(RenderJob).filter(RenderJob.project_id == project_id)
                  .order_by(RenderJob.created_at.desc()).all()):
            newest = newest or j
            latest.setdefault(j.aspect, j)
        # jobs from the most recent render request (same batch = created within a few seconds of the newest)
        batch = [j for j in latest.values() if newest and abs((newest.created_at - j.created_at).total_seconds()) < 30]
        assets = db.query(Asset).filter(Asset.project_id == project_id).order_by(Asset.created_at.desc()).all()
        return {
            "project": {"id": project.id, "name": project.name, "genre": project.genre},
            "brief": json.loads(pb.brief_json or "{}"),
            "trends": json.loads(pb.trends_json or "{}"),
            "street": json.loads(pb.street_json) if pb.street_json else None,
            "music_source": pb.music_source, "step": pb.step, "error": pb.step_error, "auto": bool(pb.auto),
            "assets": [{"id": a.id, "kind": a.kind, "filename": a.filename} for a in assets],
            "render": _summary(batch),
            "renders": [{"id": j.id, "aspect": j.aspect, "status": j.status, "progress": j.progress, "error": j.error,
                         "download_url": f"/api/render-jobs/{j.id}/download" if j.status == "completed" else None}
                        for j in sorted(latest.values(), key=lambda j: j.aspect)],
        }
    finally:
        db.close()


# ---------- step 1 ----------
def create_from_trends(region: str | None = None, auto: bool = False, genre: str | None = None,
                       style: str | None = None) -> str:
    trends = fetch_trends(region, genre)
    db = SessionLocal()
    try:
        brief = make_brief(trends, _used_cities(db))
        brief["visual_style"] = style if style in STYLES else DEFAULT_STYLE
        project = Project(name=brief["title"], genre=brief["genre"], description=brief.get("reasoning"))
        db.add(project); db.flush()
        db.add(ProjectBrief(project_id=project.id, region=trends["region"], trends_json=json.dumps(trends, ensure_ascii=False),
                            brief_json=json.dumps(brief, ensure_ascii=False), city=brief["city"],
                            step="music", auto=int(auto)))
        db.commit()
        return project.id
    finally:
        db.close()


# ---------- step 2 ----------
def make_music(project_id: str) -> dict:
    db = SessionLocal()
    try:
        project, pb = _get(db, project_id)
        brief = json.loads(pb.brief_json)
        name = str(uuid.uuid4())
        path, source = generate_music(brief, Path(settings.storage_dir) / "audio" / project_id, name)
        asset = _add_asset(db, project_id, "audio", path, f"{brief['title']}{path.suffix}")
        pb.music_source, pb.step, pb.step_error = source, "street", None
        db.commit()
        return {"id": asset.id, "kind": "audio", "filename": asset.filename, "source": source}
    except Exception as exc:
        db.rollback()
        _mark_error(project_id, f"Tạo nhạc: {exc}")
        raise
    finally:
        db.close()


# ---------- step 3 ----------
def make_street(project_id: str, aspect: str = "16:9", new_city: bool = False) -> dict:
    db = SessionLocal()
    try:
        project, pb = _get(db, project_id)
        brief = json.loads(pb.brief_json)
        if new_city:
            used = _used_cities(db) | {brief.get("city", "")}
            city = pick_city(brief.get("scene", "night"), used)
            brief.update(city=city["city"], country=city["country"], street_search_query=city["query"])
            pb.brief_json, pb.city = json.dumps(brief, ensure_ascii=False), city["city"]
        results, errors, info = [], [], {}
        for asp in aspects_for(aspect):
            try:
                name = str(uuid.uuid4())
                path, info_one = fetch_street_clip(brief, asp, Path(settings.storage_dir) / "video" / project_id, name)
            except Exception as exc:  # e.g. no portrait footage: the other format is cropped instead
                errors.append(f"{asp}: {exc}")
                continue
            asset = _add_asset(db, project_id, "video", path, f"{brief['city']} street {_tag(asp)}.mp4")
            results.append({"id": asset.id, "aspect": asp})
            info = info_one if not info else {**info, "clips": info.get("clips", 0) + info_one.get("clips", 0)}
        if not results:
            raise RuntimeError("; ".join(errors))
        info["aspects"] = [r["aspect"] for r in results]
        pb.street_json, pb.step, pb.step_error = json.dumps(info, ensure_ascii=False), "render", None
        db.commit()
        return {"assets": results, **info}
    except Exception as exc:
        db.rollback()
        _mark_error(project_id, f"Cảnh phố: {exc}")
        raise
    finally:
        db.close()


# ---------- step 4 ----------
def start_render(project_id: str, aspect: str = "16:9", style: str | None = None) -> str:
    from app.services.jobs import enqueue_render
    db = SessionLocal()
    try:
        project, pb = _get(db, project_id)
        def latest(kind: str, tag: str | None = None):
            q = db.query(Asset).filter(Asset.project_id == project_id, Asset.kind == kind)
            if tag:
                q = q.filter(Asset.filename.contains(tag))
            return q.order_by(Asset.created_at.desc()).first()

        audio = latest("audio")
        if not audio or not (latest("video") or latest("image")):
            raise StepError("Cần có nhạc (bước 2) và cảnh phố (bước 3) trước khi xuất video")
        if style in STYLES:
            brief = json.loads(pb.brief_json)
            brief["visual_style"] = style
            pb.brief_json = json.dumps(brief, ensure_ascii=False)
        job_ids = []
        for asp in aspects_for(aspect):
            background = latest("video", _tag(asp)) or latest("video") or latest("image")
            job = RenderJob(project_id=project_id, audio_asset_id=audio.id, image_asset_id=background.id, aspect=asp)
            db.add(job)
            db.flush()
            job_ids.append(job.id)
        pb.step, pb.step_error = "rendering", None
        db.commit()
    finally:
        db.close()
    for job_id in job_ids:
        enqueue_render(job_id)
    return job_ids[0]


def _mark_error(project_id: str, message: str):
    db = SessionLocal()
    try:
        pb = db.get(ProjectBrief, project_id)
        if pb:
            pb.step, pb.step_error = "error", message[:1000]
            db.commit()
    finally:
        db.close()


# ---------- automatic run ----------
def _executor() -> ThreadPoolExecutor:
    global _pipeline_executor
    with _lock:
        if _pipeline_executor is None:
            _pipeline_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")
        return _pipeline_executor


def _continue(project_id: str, aspect: str, style: str | None):
    try:
        make_music(project_id)
        make_street(project_id, aspect)
        start_render(project_id, aspect, style)
    except Exception:
        logger.exception("Auto pipeline for %s stopped", project_id)  # step error already recorded


def run_auto(region: str | None = None, aspect: str = "16:9", genre: str | None = None,
             style: str | None = None) -> str:
    """Step 1 runs now (so the caller gets the project id); steps 2-4 continue in the background."""
    project_id = create_from_trends(region, auto=True, genre=genre, style=style)
    _executor().submit(_continue, project_id, aspect, style)
    return project_id


def options() -> dict:
    return {"genres": GENRE_NAMES, "styles": list(STYLES), "cities": [c["city"] for c in CITIES]}
