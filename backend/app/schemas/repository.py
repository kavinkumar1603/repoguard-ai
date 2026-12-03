from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RepositoryCreateRequest(BaseModel):
    """Request payload for connecting a public GitHub repository."""

    url: str = Field(..., min_length=1, max_length=500, description="Public GitHub repository URL")


class RepositoryResponse(BaseModel):
    """Response representation of a connected repository."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str
    name: str
    url: str
    branch: str | None = None
    original_commit_hash: str | None = None
    latest_commit_hash: str | None = None
    local_path: str | None = None
    clone_status: str
    analysis_status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
