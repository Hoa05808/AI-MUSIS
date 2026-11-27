import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Text, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

def uid(): return str(uuid.uuid4())

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(200))
    genre: Mapped[str] = mapped_column(String(80), default="EDM")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    kind: Mapped[str] = mapped_column(String(30))
    filename: Mapped[str] = mapped_column(String(255))
    path: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(String(120))
    license_status: Mapped[str] = mapped_column(String(30), default="unverified")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class RenderJob(Base):
    __tablename__ = "render_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    audio_asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"))
    image_asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"))
    aspect: Mapped[str] = mapped_column(String(10), default="16:9")
    status: Mapped[str] = mapped_column(String(30), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    output_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"))
    duration_seconds: Mapped[float] = mapped_column(Float)
    bpm: Mapped[float] = mapped_column(Float)
    analysis_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ProjectBrief(Base):
    """AI studio state for a project: the trends it came from, the brief, and pipeline progress."""
    __tablename__ = "project_briefs"
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    region: Mapped[str] = mapped_column(String(10), default="VN")
    trends_json: Mapped[str] = mapped_column(Text, default="{}")
    brief_json: Mapped[str] = mapped_column(Text, default="{}")
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    music_source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    street_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    # pipeline step: brief, music, street, rendering, done, error
    step: Mapped[str] = mapped_column(String(30), default="brief")
    step_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    auto: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
