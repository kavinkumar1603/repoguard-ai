from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.benchmark_package import BenchmarkPackageResponse
from app.services.package_service import (
    PackagePreconditionError,
    generate_benchmark_package,
    get_latest_package_for_task,
    get_package_by_id,
)
from app.services.repository_service import get_repository
from app.services.task_service import get_task_by_id

router = APIRouter(tags=["Benchmark Task Packages"])


@router.post(
    "/api/tasks/{task_db_id}/package",
    response_model=BenchmarkPackageResponse,
    status_code=status.HTTP_201_CREATED,
)
def export_benchmark_package(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> BenchmarkPackageResponse:
    """Generate, validate, and export a reproducible benchmark task package."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )

    repo = get_repository(db, task.repository_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    try:
        pkg = generate_benchmark_package(db=db, task=task, repo=repo)
    except PackagePreconditionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return BenchmarkPackageResponse.model_validate(pkg)


@router.get(
    "/api/tasks/{task_db_id}/package",
    response_model=BenchmarkPackageResponse,
)
def get_task_package(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> BenchmarkPackageResponse:
    """Retrieve the latest benchmark package metadata and validation report for a task."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )

    pkg = get_latest_package_for_task(db, task_db_id)
    if pkg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No benchmark package exported for this task.",
        )
    return BenchmarkPackageResponse.model_validate(pkg)


@router.get("/api/packages/{package_id}/download")
def download_benchmark_package(
    package_id: int,
    db: Session = Depends(get_db),
) -> FileResponse:
    """Download the reproducible benchmark task package ZIP archive."""
    pkg = get_package_by_id(db, package_id)
    if pkg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark package not found.",
        )

    archive = Path(pkg.archive_path)
    if not archive.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Benchmark package archive file is missing on disk.",
        )

    return FileResponse(
        path=str(archive),
        media_type="application/zip",
        filename=f"{pkg.package_code}.zip",
    )
