from pydantic import BaseModel, Field
from typing import Literal

class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    genre: str = "EDM"
    description: str | None = None

class RenderCreate(BaseModel):
    project_id: str
    audio_asset_id: str
    image_asset_id: str
    aspect: Literal["16:9", "9:16"] = "16:9"


class StudioCreate(BaseModel):
    region: str | None = Field(default=None, max_length=5)
    genre: str | None = Field(default=None, description="Genre name from /api/studio/options, or null/'auto' for the hottest")
    style: Literal["none", "ring", "player", "line", "neon", "mirror", "wave"] | None = None

Aspect = Literal["16:9", "9:16", "both"]

class StudioRender(BaseModel):
    aspect: Aspect = "16:9"
    style: Literal["none", "ring", "player", "line", "neon", "mirror", "wave"] | None = None

Vocals = Literal["none", "vi", "en"]

class StudioMusic(BaseModel):
    vocals: Vocals | None = Field(default=None, description="none = instrumental, vi/en = sung with original lyrics")
    new_lyrics: bool = False

class AutoRunCreate(StudioCreate):
    aspect: Aspect = "16:9"
    vocals: Vocals | None = None
