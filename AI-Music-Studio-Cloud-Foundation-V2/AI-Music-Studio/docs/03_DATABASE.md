# Database

Tables created by SQLAlchemy:
- projects
- assets
- render_jobs
- analyses

Production additions recommended:
- users, roles, audit_logs
- ai_providers, provider_models, api_usage
- licenses, rights_evidence
- music_generation_jobs, image_generation_jobs, motion_jobs
- visualizer_presets, render_profiles
- channels, publishing_jobs, publication_results
- alembic migrations, backups and retention policy

SQLite is for local/single-instance MVP. Use PostgreSQL for multi-user/server deployments.
