from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GeneratedFileChange(BaseModel):
    """A single modified or added file produced by the model."""

    path: str = Field(..., min_length=1, max_length=500)
    content: str


class GeneratedImplementationOutput(BaseModel):
    """Structured file-changes output from Gemini, converted deterministically to a Git diff."""

    summary: str = Field(..., min_length=15, max_length=2000)
    file_changes: list[GeneratedFileChange] = Field(..., min_length=1)


class GeneratedPatchOutput(BaseModel):
    """Structured JSON output expected from Gemini when generating a reference patch."""

    summary: str = Field(..., min_length=15, max_length=2000)
    patch: str = Field(..., min_length=10)
    expected_changed_files: list[str] = Field(..., min_length=1)

    @field_validator("expected_changed_files")
    @classmethod
    def validate_files(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if isinstance(v, str) and v.strip()]
        if not cleaned:
            raise ValueError("expected_changed_files must contain at least one path.")
        return cleaned


class ReferenceImplementationReviewRequest(BaseModel):
    """Request payload for human review of a reference implementation."""

    status: Literal["approved", "rejected", "pending_review"]


class ReferenceImplementationResponse(BaseModel):
    """Human-review API response for a reference implementation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    repository_id: int
    starting_commit_hash: str
    reference_commit_hash: str | None = None
    patch_content: str | None = None
    implementation_summary: str | None = None
    changed_files: list[str]
    original_tests_passed: bool
    test_output: str | None = None
    validation_passed: bool
    validation_details: dict[str, Any] | None = None
    status: str
    error_message: str | None = None
    model_name: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    created_at: datetime
    updated_at: datetime
