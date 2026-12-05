from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EvaluationScore(Base):
    """Database model storing deterministic benchmark scores and evidence for an agent run."""

    __tablename__ = "evaluation_scores"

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
    execution_report_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("execution_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    security_report_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("security_quality_reports.id", ondelete="CASCADE"),
        nullable=False,
    )

    feature_correctness_score: Mapped[float] = mapped_column(Float, nullable=False)
    regression_safety_score: Mapped[float] = mapped_column(Float, nullable=False)
    security_score: Mapped[float] = mapped_column(Float, nullable=False)
    architecture_consistency_score: Mapped[float] = mapped_column(Float, nullable=False)
    code_change_efficiency_score: Mapped[float] = mapped_column(Float, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)

    critical_security_failure: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    critical_regression_failure: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )

    weights_used: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    explanations: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    scoring_evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
