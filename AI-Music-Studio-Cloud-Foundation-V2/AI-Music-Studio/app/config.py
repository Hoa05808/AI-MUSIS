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
    public_base_url: str = "http://127.0.0.1:8000"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
Path("./data").mkdir(exist_ok=True)
