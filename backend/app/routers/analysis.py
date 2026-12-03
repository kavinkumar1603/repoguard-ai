from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.analysis import RepositoryAnalysisResponse
from app.services.analysis_service import (
    RepositoryNotClonedError,
    get_latest_analysis,
    perform_analysis_task,
    start_repository_analysis,
)
from app.services.repository_service import get_repository

router = APIRouter(prefix="/api/repositories", tags=["Repository Analysis"])


@router.post(
    "/{repo_id}/analysis",
    response_model=RepositoryAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_repository_analysis(
    repo_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RepositoryAnalysisResponse:
    """Start the Repository Intelligence Engine analysis for a cloned repository."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    try:
        analysis = start_repository_analysis(db, repo)
    except RepositoryNotClonedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    background_tasks.add_task(perform_analysis_task, analysis.id)
    return RepositoryAnalysisResponse.model_validate(analysis)


@router.get(
    "/{repo_id}/analysis",
    response_model=RepositoryAnalysisResponse,
)
def get_repository_analysis(
    repo_id: int,
    db: Session = Depends(get_db),
) -> RepositoryAnalysisResponse:
    """Retrieve the latest analysis status and JSON report for a repository."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    analysis = get_latest_analysis(db, repo_id)
    if analysis is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analysis found for this repository.",
        )
    return RepositoryAnalysisResponse.model_validate(analysis)
