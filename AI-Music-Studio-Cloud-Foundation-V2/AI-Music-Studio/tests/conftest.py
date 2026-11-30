"""Point the app at a throwaway database and storage folder BEFORE app modules are imported,
so running the tests never writes into data/music_studio.db or ./storage."""
import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="ai-music-studio-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_tmp / "storage")
os.environ["RENDER_BACKEND"] = "local"
os.environ["APP_ENV"] = "test"
os.environ["TELEGRAM_BOT_TOKEN"] = ""   # tests never talk to the real Telegram bot
os.environ["AUTO_RUN_TIMES"] = ""
