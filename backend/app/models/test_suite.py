from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TestSuite(Base):
    """Database model storing generated functional & regression test suites separately
    from reference implementations, along with dual-worktree and mutation results.
    """

    __tablename__ = "test_suites"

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
    starting_commit_hash: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_commit_hash: Mapped[str] = mapped_column(String(40), nullable=False)
    framework: Mapped[str] = mapped_column(String(50), nullable=False)

    functional_test_file: Mapped[str] = mapped_column(String(500), nullable=False)
    functional_test_code: Mapped[str] = mapped_column(Text, nullable=False)
    functional_test_cases: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    regression_test_file: Mapped[str] = mapped_column(String(500), nullable=False)
    regression_test_code: Mapped[str] = mapped_column(Text, nullable=False)
    regression_test_cases: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    # Validation results
    reference_functional_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    reference_regression_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    original_functional_failed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    original_regression_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    # Mutation testing metrics
    mutations_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mutations_killed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mutation_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mutation_results: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )

    execution_logs: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    validation_passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_review"
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
