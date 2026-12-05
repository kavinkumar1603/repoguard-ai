from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class BenchmarkPackageResponse(BaseModel):
    """API response schema for a generated benchmark task package."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    repository_id: int
    reference_implementation_id: int
    test_suite_id: int
    package_code: str
    archive_path: str
    archive_sha256: str
    package_manifest: dict[str, Any]
    validation_passed: bool
    independent_execution_verified: bool
    validation_report: dict[str, Any]
    status: str
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
