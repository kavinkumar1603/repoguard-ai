from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AgentProviderInfo(BaseModel):
    """Describes an available AI coding agent provider adapter."""

    provider: str
    display_name: str
    default_model: str


class AgentRunRequest(BaseModel):
    """Request payload to configure and execute a coding agent benchmark run."""

    provider: str = Field(default="gemini", min_length=1, max_length=64)
    model_name: str | None = Field(default=None, max_length=100)
    temperature: float = Field(default=0.2, ge=0.0, le=1.0)
    timeout_seconds: int = Field(default=120, ge=10, le=600)


class AgentEvaluationRunResponse(BaseModel):
    """API response schema for an agent evaluation execution record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    repository_id: int
    provider: str
    model_name: str
    starting_commit_hash: str
    agent_commit_hash: str | None = None
    agent_summary: str | None = None
    agent_patch: str | None = None
    modified_files: list[str]
    status: str
    error_message: str | None = None
    execution_time_ms: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    agent_config: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
