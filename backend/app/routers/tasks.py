from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.task import (
    FeatureTaskResponse,
    TaskGenerateRequest,
    TaskGenerationResponse,
    TaskReviewRequest,
)
from app.services.ai import GeminiConfigurationError, GeminiServiceError
from app.services.repository_service import get_repository
from app.services.task_service import (
    AnalysisRequiredError,
    generate_tasks_for_repository,
    get_task_by_id,
    list_tasks_for_repository,
    update_task_review_status,
)

router = APIRouter(tags=["Feature Tasks"])


@router.post(
    "/api/repositories/{repo_id}/tasks/generate",
    response_model=TaskGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_repository_tasks(
    repo_id: int,
    payload: TaskGenerateRequest | None = None,
    db: Session = Depends(get_db),
) -> TaskGenerationResponse:
    """Generate and validate feature-development tasks using Google Gemini."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )

    req = payload or TaskGenerateRequest()
    try:
        return generate_tasks_for_repository(
            db=db,
            repo=repo,
            max_tasks=req.max_tasks,
            focus_area=req.focus_area,
        )
    except AnalysisRequiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except GeminiConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except GeminiServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get(
    "/api/repositories/{repo_id}/tasks",
    response_model=list[FeatureTaskResponse],
)
def get_repository_tasks(
    repo_id: int,
    db: Session = Depends(get_db),
) -> list[FeatureTaskResponse]:
    """List all generated feature tasks for a repository."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    tasks = list_tasks_for_repository(db, repo_id)
    return [FeatureTaskResponse.model_validate(t) for t in tasks]


@router.patch(
    "/api/tasks/{task_db_id}/review",
    response_model=FeatureTaskResponse,
)
def review_feature_task(
    task_db_id: int,
    payload: TaskReviewRequest,
    db: Session = Depends(get_db),
) -> FeatureTaskResponse:
    """Approve, reject, or reset a generated feature task."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )
    updated = update_task_review_status(db, task, payload.status)
    return FeatureTaskResponse.model_validate(updated)
