# Architecture

- Desktop client (planned): C# WinForms/WPF.
- Backend: FastAPI.
- Persistence: SQLAlchemy with SQLite default and PostgreSQL URL support.
- Media: FFmpeg + librosa.
- Storage: local persistent volume in MVP; object storage can replace it later.
- Provider adapters: isolate vendor-specific APIs behind interfaces.

For production, move rendering into a dedicated worker queue (Celery/RQ/Arq) and use Redis or a managed queue. The current MVP starts a background thread and is suitable for single-user testing, not high-availability production.
