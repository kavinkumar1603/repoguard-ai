from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ExecuteAgentRunRequest(BaseModel):
    """Request payload to execute an agent run inside an isolated Docker container."""

    timeout_seconds: int = Field(default=120, ge=10, le=600)
    cpu_limit: str = Field(default="1.0", max_length=16)
    memory_limit: str = Field(default="512m", max_length=16)


class ExecutionReportResponse(BaseModel):
    """API response schema for an isolated Docker execution report."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_run_id: int
    task_id: int
    test_suite_id: int
    docker_image: str
    status: str
    original_tests_passed: bool
    functional_tests_passed: bool
    regression_tests_passed: bool
    passed_count: int
    failed_count: int
    error_count: int
    duration_ms: int
    stdout: str | None = None
    stderr: str | None = None
    suite_details: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
