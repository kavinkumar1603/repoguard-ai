from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class RepositoryAnalysisResponse(BaseModel):
    """API response schema for a repository analysis record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    status: str
    analyzed_commit_hash: str | None = None
    report_json: dict[str, Any] | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
