from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ScoringWeights(BaseModel):
    """Configurable weights for the 5 evaluation dimensions (must sum to 100)."""

    feature_correctness: float = Field(default=30.0, ge=0.0, le=100.0)
    regression_safety: float = Field(default=25.0, ge=0.0, le=100.0)
    security: float = Field(default=20.0, ge=0.0, le=100.0)
    architecture_consistency: float = Field(default=15.0, ge=0.0, le=100.0)
    code_change_efficiency: float = Field(default=10.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def validate_sum(self) -> "ScoringWeights":
        total = (
            self.feature_correctness
            + self.regression_safety
            + self.security
            + self.architecture_consistency
            + self.code_change_efficiency
        )
        if abs(total - 100.0) > 1e-6:
            raise ValueError(f"Scoring weights must sum to 100.0 (got {total}).")
        return self


class ComputeScoreRequest(BaseModel):
    """Optional request payload to override default scoring weights."""

    weights: ScoringWeights | None = None


class EvaluationScoreResponse(BaseModel):
    """API response schema for a deterministic evaluation score report."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_run_id: int
    task_id: int
    execution_report_id: int
    security_report_id: int
    feature_correctness_score: float
    regression_safety_score: float
    security_score: float
    architecture_consistency_score: float
    code_change_efficiency_score: float
    total_score: float
    critical_security_failure: bool
    critical_regression_failure: bool
    weights_used: dict[str, float]
    explanations: dict[str, str]
    scoring_evidence: dict[str, Any]
    created_at: datetime
    updated_at: datetime
