from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SecurityQualityReport(Base):
    """Database model storing security & code quality analysis for an AI agent run."""

    __tablename__ = "security_quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("agent_evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("feature_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    starting_commit_hash: Mapped[str] = mapped_column(String(40), nullable=False)
    agent_commit_hash: Mapped[str] = mapped_column(String(40), nullable=False)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    tools_used: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    modified_files: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    added_dependencies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    removed_dependencies: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    auth_changes: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    findings: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    newly_introduced_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    pre_existing_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    inconclusive_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    disclaimer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Static analysis identifies known patterns and potential risks; it does not prove that an application is secure.",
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
