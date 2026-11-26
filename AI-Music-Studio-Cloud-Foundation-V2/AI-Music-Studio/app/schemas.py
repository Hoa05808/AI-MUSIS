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
