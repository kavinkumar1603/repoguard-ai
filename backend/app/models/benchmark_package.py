from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BenchmarkPackage(Base):
    """Database model storing reproducible benchmark task packages and validation reports."""

    __tablename__ = "benchmark_packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("feature_tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    repository_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("repositories.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reference_implementation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("reference_implementations.id", ondelete="CASCADE"),
        nullable=False,
    )
    test_suite_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("test_suites.id", ondelete="CASCADE"),
        nullable=False,
    )

    package_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    archive_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    archive_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    package_manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    validation_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    independent_execution_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    validation_report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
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
