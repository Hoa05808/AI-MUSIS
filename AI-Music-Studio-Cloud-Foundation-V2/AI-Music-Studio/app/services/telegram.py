"""Telegram review bot.

After an automatic run finishes, the videos are sent to the owner's Telegram with two buttons:
  💾 Lưu      -> the full-quality videos are copied to SAVE_DIR (default D:/Music)
  ✏️ Sửa lại  -> pick a step to redo (music / city footage / video render); the pipeline redoes it,
                 renders again and sends the new version for review.

Setup: create a bot with @BotFather, put TELEGRAM_BOT_TOKEN=... in .env, restart, then send /start
to the bot. The first chat that sends /start becomes the owner (stored in data/telegram.json) unless
TELEGRAM_CHAT_ID is set; every other chat is ignored.

Commands: /start, /tao (new automatic song now), /help.
"""
import json
import logging
import shutil
import subprocess
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

STATE_FILE = Path("./data/telegram.json")
MAX_UPLOAD = 48 * 1024 * 1024  # Telegram bots may upload up to 50 MB
REDO_STEPS = {"music": "🎵 Tạo nhạc lại", "street": "🏙 Đổi cảnh thành phố", "render": "🌈 Thêm / đổi hiệu ứng sóng nhạc",
              "fxoff": "🚫 Bỏ hiệu ứng sóng nhạc"}

_stop = threading.Event()
_thread: threading.Thread | None = None


# ---------------- low level ----------------
def enabled() -> bool:
    return bool(settings.telegram_bot_token)


def _client(timeout: float = 60) -> httpx.Client:
    return httpx.Client(timeout=timeout, proxy=settings.telegram_proxy or None)


def call(method: str, data: dict | None = None, files: dict | None = None, timeout: float = 60) -> dict:
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/{method}"
    with _client(timeout) as c:
        if files:
            form = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v))
                    for k, v in (data or {}).items()}
            r = c.post(url, data=form, files=files)
        else:
            r = c.post(url, json=data or {})
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not body.get("ok"):
        raise RuntimeError(f"Telegram {method}: {body.get('description') or r.status_code}")
    return body["result"]


def _load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(st: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(st), encoding="utf-8")


def owner_chat() -> int | None:
    if settings.telegram_chat_id:
        return int(settings.telegram_chat_id)
    return _load_state().get("chat_id")


def send_text(text: str, buttons: list[list[dict]] | None = None, chat_id: int | None = None) -> dict | None:
    chat = chat_id or owner_chat()
    if not enabled() or not chat:
        return None
    data = {"chat_id": chat, "text": text, "parse_mode": "HTML"}
    if buttons:
        data["reply_markup"] = {"inline_keyboard": buttons}
    return call("sendMessage", data)


def _esc(s) -> str:
    return str(s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------- keyboards ----------------
def review_buttons(pid: str) -> list[list[dict]]:
    return [[{"text": "💾 Lưu", "callback_data": f"save:{pid}"},
             {"text": "✏️ Sửa lại", "callback_data": f"fix:{pid}"}],
            [{"text": "⏭ Bỏ qua", "callback_data": f"skip:{pid}"},
             {"text": "🆕 Tạo bài mới", "callback_data": f"new:{pid}"}]]


def fix_buttons(pid: str) -> list[list[dict]]:
    from app.services.pipeline import state
    style = (((state(pid) or {}).get("brief") or {}).get("visual_style")) or "none"
    labels = dict(REDO_STEPS)
    if style == "none":
        labels.pop("fxoff")
        labels["render"] = "🌈 Thêm hiệu ứng sóng nhạc"
    else:
        labels["render"] = "🌈 Đổi kiểu hiệu ứng sóng nhạc"
    rows = [[{"text": label, "callback_data": f"redo:{step}:{pid}"}] for step, label in labels.items()]
    rows.append([{"text": "⬅ Quay lại", "callback_data": f"back:{pid}"}])
    return rows


# ---------------- files ----------------
def safe_name(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text or "").replace("đ", "d").replace("Đ", "D"))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = "".join(ch if ch.isalnum() or ch in " -_." else " " for ch in text)
    return " ".join(text.split())[:80] or "video"


def _completed(project_id: str) -> list:
    """Newest completed render per aspect."""
    from app.db import SessionLocal
    from app.models import RenderJob
    db = SessionLocal()
    try:
        latest = {}
        for j in (db.query(RenderJob).filter(RenderJob.project_id == project_id, RenderJob.status == "completed")
                  .order_by(RenderJob.created_at.desc()).all()):
            if j.output_path and Path(j.output_path).exists():
                latest.setdefault(j.aspect, (j.aspect, j.output_path))
        return sorted(latest.values())
    finally:
        db.close()


def save_outputs(project_id: str, dest: str | None = None) -> list[Path]:
    """Copy the full-quality videos to SAVE_DIR as 'Title - City - 16x9.mp4' (never overwrites)."""
    from app.services.pipeline import state
    st = state(project_id) or {}
    brief = st.get("brief") or {}
    folder = Path(dest or settings.save_dir)
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    for aspect, src in _completed(project_id):
        base = safe_name(f"{brief.get('title', 'video')} - {brief.get('city', '')} - {aspect.replace(':', 'x')}")
        target = folder / f"{base}.mp4"
        n = 2
        while target.exists():
            target = folder / f"{base} ({n}).mp4"; n += 1
        shutil.copy2(src, target)
        saved.append(target)
    return saved


def preview(src: str, aspect: str) -> Path:
    """A copy small enough for Telegram (<48 MB, 720p). The saved file keeps full quality."""
    src_p = Path(src)
    portrait = aspect == "9:16"
    # vertical videos are watched full-screen on the phone: 720x1280 with a bigger budget stays sharp
    PREVIEW_MB = max(3, settings.telegram_preview_mb) * (1.6 if portrait else 1)
    if src_p.stat().st_size <= PREVIEW_MB * 1024 * 1024:
        return src_p
    out = src_p.with_name(f"{src_p.stem}.tg{int(PREVIEW_MB)}{'p' if portrait else 'l'}.mp4")
    if out.exists() and out.stat().st_size <= PREVIEW_MB * 1024 * 1024 * 1.1:
        return out
    from app.services.renderer import audio_duration
    try:
        seconds = max(10.0, audio_duration(str(src_p)))
    except Exception:
        seconds = float(settings.music_length_seconds)
    kbps = int(min(4000, max(400, (PREVIEW_MB - 1) * 8192 / seconds - 128)))
    scale = "scale=720:-2:flags=lanczos" if portrait else "scale=960:-2:flags=lanczos"
    cmd = [settings.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(src_p), "-vf", scale,
           "-c:v", "libx264", "-preset", "medium", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.2)}k",
           "-bufsize", f"{kbps * 2}k", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, timeout=1800)
    return out


# ---------------- review message ----------------
def caption(st: dict) -> str:
    b, street, trends = st.get("brief") or {}, st.get("street") or {}, st.get("trends") or {}
    cities = " · ".join(street.get("cities") or [b.get("city", "")])
    vocals = {"vi": "giọng Việt", "en": "giọng Anh"}.get(b.get("vocals"), "không lời")
    hot = ""
    scores = trends.get("genre_scores") or []
    if scores and trends.get("mode") != "chosen":
        hot = f"\n🔥 Thể loại hot nhất: {_esc(scores[0]['genre'])} ({scores[0]['views']:,} lượt xem)"
    return (f"🎶 <b>{_esc(b.get('title'))}</b>\n{_esc(b.get('genre'))} · {b.get('bpm', '')} BPM · {vocals}{hot}\n"
            f"📍 {_esc(cities)}, {_esc(b.get('country'))}")


_send_lock = threading.Lock()


def send_review_async(project_id: str):
    """Upload in its own thread so a slow connection never holds up the next song."""
    def run():
        with _send_lock:  # one upload at a time
            try:
                send_review(project_id)
            except Exception as exc:
                logger.exception("Telegram review failed")
                try:
                    send_text(f"⚠️ Video đã xuất xong nhưng gửi Telegram lỗi: <code>{_esc(exc)}</code>")
                except Exception:
                    pass
    threading.Thread(target=run, name="telegram-send", daemon=True).start()


def send_review(project_id: str):
    """Send the finished videos plus the Lưu / Sửa lại buttons."""
    from app.services.pipeline import state
    if not enabled() or not owner_chat():
        logger.info("Telegram not configured; review for %s not sent", project_id)
        return
    st = state(project_id) or {}
    cap = caption(st)
    videos = _completed(project_id)
    if not videos:
        send_text(f"⚠️ {cap}\nKhông có video nào xuất xong.", fix_buttons(project_id))
        return
    b = st.get("brief") or {}
    send_text(f"📨 Đang gửi bài <b>{_esc(b.get('title'))}</b> · {_esc(b.get('city'))} "
              f"({len(videos)} video, vài phút)…")
    for i, (aspect, src) in enumerate(videos):
        path = preview(src, aspect)
        w, h = (960, 540) if aspect == "16:9" else (720, 1280)
        data = {"chat_id": owner_chat(), "caption": f"{cap}\n🎬 Khổ {aspect}", "parse_mode": "HTML",
                "supports_streaming": "true", "width": w, "height": h}
        if i == len(videos) - 1:   # buttons sit on the video itself, so they always belong to this song
            data["caption"] += "\n👇 Duyệt bài này:"
            data["reply_markup"] = {"inline_keyboard": review_buttons(project_id)}
        with open(path, "rb") as f:
            call("sendVideo", data, files={"video": (path.name, f, "video/mp4")}, timeout=900)


def send_error(project_id: str, message: str):
    from app.services.pipeline import state
    st = state(project_id) or {}
    title = (st.get("brief") or {}).get("title", "")
    send_text(f"⚠️ Bài <b>{_esc(title)}</b> bị lỗi:\n<code>{_esc(message[:800])}</code>\nChọn bước để làm lại:",
              fix_buttons(project_id))


# ---------------- update handling ----------------
def _start_new():
    """New automatic song: hottest genre -> music -> city -> video -> sent here for review."""
    from app.services import pipeline
    try:
        pid = pipeline.run_auto(aspect=settings.auto_aspect, vocals=settings.auto_vocals or None)
    except Exception as exc:
        send_text(f"⚠️ Không tạo được bài mới: <code>{_esc(exc)}</code>")
        return
    st = pipeline.state(pid) or {}
    queued = pipeline.active().get("queued", 0)
    wait = f"\n(Đang chờ {queued - 1} việc trước làm xong.)" if queued > 1 else ""
    send_text(f"⏳ Bắt đầu bài mới: {caption(st)}\nKhoảng 10–20 phút nữa video sẽ được gửi tới đây.{wait}")

def _authorized(chat_id: int) -> bool:
    owner = owner_chat()
    return owner is not None and int(chat_id) == int(owner)


def handle_update(upd: dict):
    from app.services import pipeline
    msg = upd.get("message")
    if msg and msg.get("text"):
        chat = msg["chat"]["id"]
        text = msg["text"].strip().split()[0].split("@")[0].lower()
        if text == "/start":
            if owner_chat() is None:
                _save_state({**_load_state(), "chat_id": chat})
            if _authorized(chat):
                send_text("✅ Đã kết nối AI Music Studio.\nKhi có video mới, tôi sẽ gửi để bạn duyệt.\n"
                          "Gõ /tao để tạo một bài mới ngay.", chat_id=chat)
            return
        if not _authorized(chat):
            return
        if text in ("/tao", "/auto"):
            _start_new()
        elif text == "/help":
            send_text("/tao - tạo bài mới tự động (chọn thể loại hot nhất)\n"
                      "Sau mỗi video: 💾 Lưu vào " + _esc(settings.save_dir) +
                      ", ✏️ Sửa lại, ⏭ Bỏ qua hoặc 🆕 Tạo bài mới.")
        return

    cq = upd.get("callback_query")
    if not cq:
        return
    chat = cq["message"]["chat"]["id"]
    mid = cq["message"]["message_id"]
    if not _authorized(chat):
        return
    data = cq.get("data", "")
    kind, _, rest = data.partition(":")

    def answer(text=""):
        try:
            call("answerCallbackQuery", {"callback_query_id": cq["id"], "text": text})
        except Exception:
            pass

    def markup(buttons):
        try:
            call("editMessageReplyMarkup", {"chat_id": chat, "message_id": mid,
                                            "reply_markup": {"inline_keyboard": buttons or []}})
        except Exception:
            pass

    if kind == "save":
        answer("Đang lưu…")
        try:
            saved = save_outputs(rest)
        except Exception as exc:
            send_text(f"⚠️ Lưu lỗi: <code>{_esc(exc)}</code>")
            return
        markup([])
        files = "\n".join(f"• {_esc(p)}" for p in saved) or "(không có video)"
        send_text(f"✅ Đã lưu:\n{files}")
    elif kind == "skip":
        answer("Đã bỏ qua")
        markup([])
        from app.services.pipeline import state
        b = (state(rest) or {}).get("brief") or {}
        send_text(f"⏭ Đã bỏ qua bài <b>{_esc(b.get('title'))}</b> · {_esc(b.get('city'))} (không lưu).",
                  [[{"text": "🆕 Tạo bài mới", "callback_data": "new:-"}]])
    elif kind == "new":
        answer("Đang tạo bài mới…")
        markup([])
        _start_new()
    elif kind == "fix":
        answer()
        markup(fix_buttons(rest))
    elif kind == "back":
        answer()
        markup(review_buttons(rest))
    elif kind == "redo":
        step, _, pid = rest.partition(":")
        if step not in REDO_STEPS:
            return answer()
        answer("Đang làm lại…")
        markup([])
        send_text(f"⏳ {REDO_STEPS[step]}… xong sẽ gửi video mới để bạn duyệt.")
        pipeline.redo(pid, step)
    else:
        answer()


# ---------------- polling + schedule ----------------
def _poll_loop():
    offset = _load_state().get("offset")
    while not _stop.is_set():
        try:
            data = {"timeout": 30, "allowed_updates": ["message", "callback_query"]}
            if offset:
                data["offset"] = offset
            updates = call("getUpdates", data, timeout=45)
            for upd in updates:
                offset = upd["update_id"] + 1
                _save_state({**_load_state(), "offset": offset})
                try:
                    handle_update(upd)
                except Exception:
                    logger.exception("Telegram update failed")
        except Exception as exc:
            logger.warning("Telegram polling: %s", exc)
            _stop.wait(10)


def _schedule_loop():
    """AUTO_RUN_TIMES=08:00,20:00 -> a new automatic song at those local times each day."""
    from app.services import pipeline
    times = {t.strip() for t in settings.auto_run_times.split(",") if t.strip()}
    done: set[str] = set()
    while not _stop.wait(20):
        now = datetime.now()
        key = now.strftime("%Y-%m-%d %H:%M")
        if now.strftime("%H:%M") in times and key not in done:
            done.add(key)
            try:
                pipeline.run_auto(aspect=settings.auto_aspect, vocals=settings.auto_vocals or None)
            except Exception:
                logger.exception("Scheduled auto run failed")


def start():
    global _thread
    if _thread is not None:
        return
    _stop.clear()
    if enabled():
        _thread = threading.Thread(target=_poll_loop, name="telegram", daemon=True)
        _thread.start()
        logger.info("Telegram bot polling started")
    if settings.auto_run_times.strip():
        threading.Thread(target=_schedule_loop, name="auto-schedule", daemon=True).start()


def stop():
    _stop.set()
