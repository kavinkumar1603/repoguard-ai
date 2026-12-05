from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GeneratedTestCaseSpec(BaseModel):
    """Metadata describing a single generated functional or regression test case."""

    name: str = Field(..., min_length=3, max_length=200)
    category: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=10, max_length=1000)


class GeneratedTestSuiteOutput(BaseModel):
    """Structured JSON output expected from Gemini when generating functional & regression tests."""

    framework: str = Field(..., min_length=2, max_length=50)
    functional_test_file: str = Field(..., min_length=5, max_length=300)
    functional_test_code: str = Field(..., min_length=20)
    functional_test_cases: list[GeneratedTestCaseSpec] = Field(..., min_length=1)
    regression_test_file: str = Field(..., min_length=5, max_length=300)
    regression_test_code: str = Field(..., min_length=20)
    regression_test_cases: list[GeneratedTestCaseSpec] = Field(..., min_length=1)

    @field_validator("functional_test_file", "regression_test_file")
    @classmethod
    def validate_test_file_path(cls, value: str) -> str:
        cleaned = value.strip().lstrip("./")
        if not cleaned or ".." in cleaned or cleaned.startswith(("/", "\\")):
            raise ValueError(f"Invalid test file path: {value}")
        return cleaned


class TestSuiteReviewRequest(BaseModel):
    """Request payload for approving or rejecting a generated test suite."""

    status: Literal["approved", "rejected", "pending_review"]


class TestSuiteResponse(BaseModel):
    """API response schema for a generated test suite and its verification results."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    repository_id: int
    starting_commit_hash: str
    reference_commit_hash: str
    framework: str
    functional_test_file: str
    functional_test_code: str
    functional_test_cases: list[dict[str, Any]]
    regression_test_file: str
    regression_test_code: str
    regression_test_cases: list[dict[str, Any]]
    reference_functional_passed: bool
    reference_regression_passed: bool
    original_functional_failed: bool
    original_regression_passed: bool
    mutations_total: int
    mutations_killed: int
    mutation_score: float
    mutation_results: list[dict[str, Any]]
    execution_logs: dict[str, Any] | None = None
    validation_passed: bool
    status: str
    error_message: str | None = None
    model_name: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    created_at: datetime
    updated_at: datetime
