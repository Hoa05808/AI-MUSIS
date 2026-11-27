# Cloud Foundation V2 — AI Music Studio

## What changed from Desktop V1
- Replaced in-process daemon threads with Redis + Celery render queue.
- Added PostgreSQL 16 as the cloud database.
- Added a dedicated worker container with concurrency=1 for the 2 vCPU / 4GB starter VPS.
- Kept API port bound to 127.0.0.1 on the host; PostgreSQL and Redis are private-network only.
- Added persistent Docker volumes and health checks.
- Added non-root container execution.

## Deploy on Ubuntu 24.04
1. Copy the project folder to `/opt/ai-music-studio`.
2. `cd /opt/ai-music-studio`
3. `cp .env.example .env`
4. Generate secrets on the VPS:
   - `openssl rand -hex 32` for `API_KEY`.
   - `openssl rand -hex 32` for `POSTGRES_PASSWORD`.
5. Put the generated values in `.env`. Use the same database password in `POSTGRES_PASSWORD` and `DATABASE_URL` if you keep the latter variable.
6. `docker compose config` — resolve any configuration errors before starting.
7. `docker compose up -d --build`
8. `docker compose ps`
9. `docker compose logs -f api worker`
10. From the VPS: `curl http://127.0.0.1:8000/health`.

## Important deployment caveats
- This is a cloud-foundation milestone, not a production-complete product.
- The current API still uses one shared API key. Do not expose it directly to a public browser; multi-user authentication and project-level authorization are required before a public Web dashboard.
- Database tables are currently created at application startup. Alembic migrations should replace this before long-term production operation.
- Uploaded files are currently stored on a shared Docker volume, not Cloudflare R2. R2 adapter and signed upload/download URLs remain to be implemented.
- Uploads are streamed to disk in chunks. Stricter content validation (e.g. ffprobe) is still required before large public uploads.
- The existing renderer handles the visualizer workflow only. It is not an AI music generation provider integration.
- The worker retries transient failures up to 2 times (job status `retrying`) and fails input errors immediately. Dead-letter monitoring should still be added before unattended production use.
- `api` and `worker` have Docker health checks; `/health` returns 503 when Redis is down and `degraded` when no worker answers.
- HTTPS/reverse proxy is not included. Until configured, keep port 8000 bound to localhost and do not open it in the firewall.
- Never commit `.env` to Git or share API keys/passwords in chat.

## Resource profile
For T1.Base 03 (2 vCPU, 4GB RAM), keep Celery concurrency at 1. Avoid simultaneous analysis and render-heavy jobs. Use R2 for large media after its integration is completed; do not fill the 20GB VPS disk with source videos.
