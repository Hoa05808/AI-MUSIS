import json
from pathlib import Path
import pytest
from app.config import settings
import app.main  # noqa: F401  (creates the tables)
from app.db import SessionLocal
from app.models import Asset, RenderJob
from app.services import pipeline, telegram


@pytest.fixture
def bot(monkeypatch, tmp_path):
    """Telegram enabled, owner chat 42, every API call recorded instead of sent."""
    monkeypatch.setattr(settings, "telegram_bot_token", "123:test")
    monkeypatch.setattr(settings, "telegram_chat_id", "")
    monkeypatch.setattr(settings, "save_dir", str(tmp_path / "Music"))
    monkeypatch.setattr(telegram, "STATE_FILE", tmp_path / "telegram.json")
    sent = []

    def fake_call(method, data=None, files=None, timeout=60):
        sent.append((method, data or {}, bool(files)))
        return {"message_id": 1}

    monkeypatch.setattr(telegram, "call", fake_call)
    return sent


def _project_with_render(monkeypatch, tmp_path) -> str:
    monkeypatch.setattr(settings, "youtube_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    pid = pipeline.create_from_trends("VN")
    video = tmp_path / "out.mp4"
    video.write_bytes(b"fake mp4")
    db = SessionLocal()
    a = Asset(project_id=pid, kind="audio", filename="a.mp3", path=str(video), mime_type="audio/mpeg")
    db.add(a); db.commit()
    for asp in ("16:9", "9:16"):
        db.add(RenderJob(project_id=pid, audio_asset_id=a.id, image_asset_id=a.id, aspect=asp,
                         status="completed", output_path=str(video)))
    db.commit(); db.close()
    return pid


def _msg(text, chat=42):
    return {"message": {"chat": {"id": chat}, "text": text}}


def _cb(data, chat=42):
    return {"callback_query": {"id": "q", "data": data, "message": {"chat": {"id": chat}, "message_id": 7}}}


def test_first_start_binds_owner_and_strangers_are_ignored(bot):
    telegram.handle_update(_msg("/start", 42))
    assert telegram.owner_chat() == 42
    n = len(bot)
    telegram.handle_update(_msg("/start", 99))
    telegram.handle_update(_cb("save:x", 99))
    assert telegram.owner_chat() == 42 and len(bot) == n  # nothing answered to chat 99


def test_review_sends_both_videos_then_save_and_fix_buttons(bot, monkeypatch, tmp_path):
    telegram.handle_update(_msg("/start"))
    pid = _project_with_render(monkeypatch, tmp_path)
    bot.clear()
    telegram.send_review(pid)
    videos = [d for m, d, f in bot if m == "sendVideo"]
    assert len(videos) == 2 and all(f for m, d, f in bot if m == "sendVideo")
    assert bot[-1][0] == "sendVideo"   # the buttons sit on the last video itself
    rows = bot[-1][1]["reply_markup"]["inline_keyboard"]
    assert [b["callback_data"] for b in rows[0]] == [f"save:{pid}", f"fix:{pid}"]
    assert [b["callback_data"] for b in rows[1]] == [f"skip:{pid}", f"new:{pid}"]


def test_save_copies_full_videos_to_save_dir(bot, monkeypatch, tmp_path):
    telegram.handle_update(_msg("/start"))
    pid = _project_with_render(monkeypatch, tmp_path)
    telegram.handle_update(_cb(f"save:{pid}"))
    files = sorted(Path(settings.save_dir).glob("*.mp4"))
    assert len(files) == 2 and {f.name.split(" - ")[-1] for f in files} == {"16x9.mp4", "9x16.mp4"}
    assert all(f.read_bytes() == b"fake mp4" for f in files)
    telegram.handle_update(_cb(f"save:{pid}"))  # saving twice never overwrites
    assert len(list(Path(settings.save_dir).glob("*.mp4"))) == 4


def test_fix_shows_step_list_and_redo_runs_that_step(bot, monkeypatch, tmp_path):
    telegram.handle_update(_msg("/start"))
    pid = _project_with_render(monkeypatch, tmp_path)
    telegram.handle_update(_cb(f"fix:{pid}"))
    rows = bot[-1][1]["reply_markup"]["inline_keyboard"]
    assert [r[0]["callback_data"] for r in rows] == [f"redo:music:{pid}", f"redo:street:{pid}",
                                                     f"redo:render:{pid}", f"back:{pid}"]  # no effect yet: no "fxoff"
    assert "Thêm hiệu ứng" in rows[2][0]["text"]
    called = []
    monkeypatch.setattr(pipeline, "redo", lambda p, s: called.append((p, s)))
    telegram.handle_update(_cb(f"redo:street:{pid}"))
    assert called == [(pid, "street")]


def test_redo_steps_call_the_right_pipeline_functions(monkeypatch):
    calls = []
    monkeypatch.setattr(pipeline, "_project_aspect", lambda p: "both")
    monkeypatch.setattr(pipeline, "make_music", lambda *a, **k: calls.append(("music", a, k)))
    monkeypatch.setattr(pipeline, "make_street", lambda *a, **k: calls.append(("street", a, k)))
    monkeypatch.setattr(pipeline, "start_render", lambda *a, **k: calls.append(("render", a)))
    monkeypatch.setattr(pipeline, "state", lambda p: {"brief": {"visual_style": "ring"}})
    monkeypatch.setattr(pipeline, "_finish", lambda p: calls.append(("finish",)))
    pipeline._redo("p", "music")
    assert [c[0] for c in calls] == ["music", "street", "render", "finish"] and calls[0][2] == {"new_lyrics": True}
    calls.clear(); pipeline._redo("p", "street")
    assert calls[0] == ("street", ("p", "both"), {"new_city": True}) and calls[1][0] == "render"
    calls.clear(); pipeline._redo("p", "render")
    assert calls[0][0] == "render" and calls[0][1][2] != "ring"   # a different visual style


def test_auto_run_sends_review_when_render_done(bot, monkeypatch, tmp_path):
    telegram.handle_update(_msg("/start"))
    pid = _project_with_render(monkeypatch, tmp_path)
    monkeypatch.setattr(pipeline, "wait_render", lambda p: ("done", None))
    monkeypatch.setattr(telegram, "send_review_async", telegram.send_review)  # run inline in the test
    bot.clear()
    pipeline._finish(pid)
    assert [m for m, d, f in bot].count("sendVideo") == 2
    monkeypatch.setattr(pipeline, "wait_render", lambda p: ("error", "Render: boom"))
    bot.clear()
    pipeline._finish(pid)
    assert "boom" in bot[-1][1]["text"] and "redo:music" in json.dumps(bot[-1][1]["reply_markup"])


def test_safe_name_strips_vietnamese_marks():
    assert telegram.safe_name("Quẩy Tới Sáng - Đà Nẵng - 16x9") == "Quay Toi Sang - Da Nang - 16x9"


def test_active_reports_running_redo_for_desktop(monkeypatch):
    seen = []
    monkeypatch.setattr(pipeline, "_redo_steps", lambda p, s: seen.append(pipeline.active()))
    monkeypatch.setattr(pipeline, "state", lambda p: {"step": "music"})
    pipeline._redo("pid-1", "music")
    assert seen[0]["project_id"] == "pid-1" and seen[0]["kind"] == "redo:music" and seen[0]["step"] == "music"
    assert pipeline.active()["project_id"] is None   # cleared when the run ends


def test_skip_saves_nothing_and_new_starts_an_auto_run(bot, monkeypatch, tmp_path):
    telegram.handle_update(_msg("/start"))
    pid = _project_with_render(monkeypatch, tmp_path)
    telegram.handle_update(_cb(f"skip:{pid}"))
    assert not list(Path(settings.save_dir).glob("*.mp4"))
    assert "Đã bỏ qua" in bot[-1][1]["text"]
    started = []
    monkeypatch.setattr(pipeline, "run_auto", lambda **k: started.append(k) or pid)
    telegram.handle_update(_cb("new:-"))
    assert started and "Bắt đầu bài mới" in bot[-1][1]["text"]


def test_redo_music_shows_music_step_while_generating(monkeypatch):
    from app.models import ProjectBrief
    monkeypatch.setattr(settings, "youtube_api_key", "")
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    pid = pipeline.create_from_trends("VN")
    seen = []

    def fake_generate(brief, out_dir, name):
        seen.append(pipeline.state(pid)["step"])
        out_dir.mkdir(parents=True, exist_ok=True)
        f = out_dir / f"{name}.mp3"; f.write_bytes(b"x")
        return f, "demo"
    monkeypatch.setattr(pipeline, "generate_music", fake_generate)
    db = SessionLocal(); db.get(ProjectBrief, pid).step = "done"; db.commit(); db.close()
    pipeline.make_music(pid, "none")
    assert seen == ["music"] and pipeline.state(pid)["step"] == "street"


def test_new_videos_have_no_sound_wave_effect_by_default(monkeypatch):
    monkeypatch.setattr(settings, "youtube_api_key", ""); monkeypatch.setattr(settings, "anthropic_api_key", "")
    pid = pipeline.create_from_trends("VN")
    assert pipeline.state(pid)["brief"]["visual_style"] == "none"
    calls = []
    monkeypatch.setattr(pipeline, "_project_aspect", lambda p: "16:9")
    monkeypatch.setattr(pipeline, "start_render", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(pipeline, "_finish", lambda p: None)
    pipeline._redo(pid, "render")
    assert calls[-1][2] not in ("none", None)          # "Thêm hiệu ứng" picks a real effect
    pipeline._redo(pid, "fxoff")
    assert calls[-1][2] == "none"
