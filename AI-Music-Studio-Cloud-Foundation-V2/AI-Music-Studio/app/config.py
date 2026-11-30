from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "AI Music Studio"
    app_env: str = "development"
    api_key: str = "change-this-to-a-long-random-secret"
    database_url: str = "sqlite:///./data/music_studio.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_dir: str = "./storage"
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    max_upload_mb: int = 500
    render_concurrency: int = 1
    # celery = Redis + worker riêng; local = render ngay trong tiến trình API; auto = celery nếu Redis trả lời
    render_backend: str = "auto"
    # Celery mode: how long the API waits for the worker to analyze a track (it may be busy rendering).
    analysis_timeout_seconds: int = 900
    public_base_url: str = "http://127.0.0.1:8000"

    # --- AI studio providers: leave a key empty to use the free demo fallback for that step ---
    youtube_api_key: str = ""        # step 1 trends (YouTube Data API v3, free quota)
    anthropic_api_key: str = ""      # step 1 creative brief (Claude)
    anthropic_model: str = "claude-opus-5-5"
    elevenlabs_music_model: str = "music_v2_5"  # used for sung songs (composition plans with lyrics)
    elevenlabs_api_key: str = ""     # step 2 music (ElevenLabs Music)
    pexels_api_key: str = ""         # step 3 street footage (Pexels, free)
    pixabay_api_key: str = ""        # step 3 street footage (Pixabay, free)
    trend_region: str = "VN"
    music_length_seconds: int = 120  # ElevenLabs track length (cost scales with length)
    demo_music_seconds: int = 60
    font_file: str = ""              # title font; auto-detected when empty
    bass_boost_db: float = 6.0       # low-end boost applied when mastering generated music
    target_lufs: float = -9.0        # loudness target (club/TikTok level; -14 = YouTube normal)
    watermark_text: str = "Hòa Pháp"  # small faint copyright mark, top-left; empty = none
    watermark_opacity: float = 0.45
    # --- automation + Telegram review (see app/services/telegram.py) ---
    telegram_bot_token: str = ""     # from @BotFather; empty = no Telegram
    telegram_chat_id: str = ""       # optional; otherwise the first chat that sends /start
    telegram_proxy: str = ""         # e.g. http://127.0.0.1:8080 if Telegram is blocked on your network
    telegram_preview_mb: int = 10    # size of the phone preview sent to Telegram (the saved file stays full quality)
    save_dir: str = "D:/Music"       # where "💾 Lưu" copies the finished videos
    auto_aspect: str = "both"        # formats made by automatic runs
    auto_vocals: str = "vi"          # none / vi / en for automatic runs
    auto_run_times: str = ""         # e.g. "08:00,20:00" = a new automatic song at those times; empty = off
    street_clips: int = 6           # real street clips joined into one montage per video (cut on the beat)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(exist_ok=True)
