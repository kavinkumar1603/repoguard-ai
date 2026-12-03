from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Repository(Base):
    """Database model representing a connected GitHub repository."""

    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    url: Mapped[str] = mapped_column(String(500), unique=True, nullable=False, index=True)
    branch: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_commit_hash: Mapped[str | None] = mapped_column(String(40), nullable=True)
    latest_commit_hash: Mapped[str | None] = mapped_column(String(40), nullable=True)
    local_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    clone_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )
    analysis_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_started"
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
