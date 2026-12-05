from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _clean_non_empty_list(values: list[str], field_name: str) -> list[str]:
    cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
    if not cleaned:
        raise ValueError(f"{field_name} must contain at least one non-empty item.")
    return cleaned


class GeneratedTaskCandidate(BaseModel):
    """Structured task output expected from the Gemini model."""

    title: str = Field(..., min_length=5, max_length=200)
    description: str = Field(..., min_length=20, max_length=2000)
    functional_requirements: list[str] = Field(..., min_length=1)
    acceptance_criteria: list[str] = Field(..., min_length=1)
    edge_cases: list[str] = Field(..., min_length=1)
    technical_constraints: list[str] = Field(..., min_length=1)
    relevant_files: list[str] = Field(..., min_length=1)
    unchanged_functionality: list[str] = Field(..., min_length=1)
    expected_behavior: str = Field(..., min_length=15, max_length=2000)
    estimated_complexity: Literal["low", "medium", "high"]

    @field_validator("title", "description", "expected_behavior")
    @classmethod
    def reject_vague_placeholders(cls, value: str) -> str:
        stripped = value.strip()
        lower = stripped.lower()
        for banned in ("tbd", "todo", "lorem ipsum", "etc.", "placeholder"):
            if banned in lower:
                raise ValueError(f"Contains vague or placeholder text: '{banned}'.")
        return stripped

    @field_validator(
        "functional_requirements",
        "acceptance_criteria",
        "edge_cases",
        "technical_constraints",
        "relevant_files",
        "unchanged_functionality",
    )
    @classmethod
    def validate_string_lists(cls, value: list[str], info) -> list[str]:
        return _clean_non_empty_list(value, info.field_name)


class GeneratedTaskBatch(BaseModel):
    """Top-level structured JSON response from Gemini."""

    tasks: list[GeneratedTaskCandidate] = Field(..., min_length=1, max_length=6)


class AIUsageSummary(BaseModel):
    """Token usage metadata from a Gemini API call."""

    model_name: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class TaskGenerateRequest(BaseModel):
    """Request payload to trigger AI feature task generation."""

    max_tasks: int = Field(default=3, ge=1, le=5)
    focus_area: str | None = Field(default=None, max_length=200)


class TaskReviewRequest(BaseModel):
    """Request payload to approve or reject a generated task."""

    status: Literal["approved", "rejected", "pending_review"]


class FeatureTaskResponse(BaseModel):
    """API response representation of a persisted feature task."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    analysis_id: int
    task_id: str
    title: str
    description: str
    starting_commit_hash: str
    functional_requirements: list[str]
    acceptance_criteria: list[str]
    edge_cases: list[str]
    technical_constraints: list[str]
    relevant_files: list[str]
    unchanged_functionality: list[str]
    expected_behavior: str
    estimated_complexity: str
    status: str
    model_name: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    created_at: datetime
    updated_at: datetime


class TaskGenerationResponse(BaseModel):
    """Response returned after generating and validating feature tasks."""

    tasks: list[FeatureTaskResponse]
    rejected_count: int
    rejected_reasons: list[str]
    usage: AIUsageSummary
