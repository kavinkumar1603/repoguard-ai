from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SecurityQualityReportResponse(BaseModel):
    """API response schema for a security and code-quality analysis report."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    agent_run_id: int
    task_id: int
    starting_commit_hash: str
    agent_commit_hash: str
    status: str
    tools_used: list[str]
    modified_files: list[str]
    added_dependencies: list[dict[str, Any]]
    removed_dependencies: list[dict[str, Any]]
    auth_changes: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    newly_introduced_count: int
    pre_existing_count: int
    inconclusive_count: int
    disclaimer: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
