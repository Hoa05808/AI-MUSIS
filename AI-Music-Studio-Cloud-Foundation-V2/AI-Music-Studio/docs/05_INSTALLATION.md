# Installation

## Windows
1. Install Python 3.11+.
2. Install FFmpeg and add `ffmpeg.exe` and `ffprobe.exe` to PATH.
3. Create venv and install requirements.
4. Copy `.env.example` to `.env`; change API_KEY.
5. Run `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
6. Visit `/docs`.

## Server
1. Use Linux VM or container host.
2. Configure a strong API_KEY and persistent volumes.
3. Put the service behind HTTPS reverse proxy (Caddy/Nginx).
4. Restrict inbound access; do not expose an unauthenticated API.
5. Back up database and storage.
6. For multiple users or concurrent jobs, migrate to PostgreSQL and a separate worker queue.
