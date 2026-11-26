import secrets
from fastapi import Header, HTTPException
from app.config import settings

async def require_api_key(x_api_key: str | None = Header(default=None)):
    # Local development convenience. Production must set a strong API_KEY.
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key")
