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
    elevenlabs_api_key: str = ""     # step 2 music (ElevenLabs Music)
    pexels_api_key: str = ""         # step 3 street footage (Pexels, free)
    pixabay_api_key: str = ""        # step 3 street footage (Pixabay, free)
    trend_region: str = "VN"
    music_length_seconds: int = 120  # ElevenLabs track length (cost scales with length)
    demo_music_seconds: int = 60
    font_file: str = ""              # title font; auto-detected when empty
    bass_boost_db: float = 6.0       # low-end boost applied when mastering generated music
    target_lufs: float = -9.0        # loudness target (club/TikTok level; -14 = YouTube normal)
    street_clips: int = 6            # real street clips joined into one montage per video (cut on the beat)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(exist_ok=True)
