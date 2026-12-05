from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.reference_implementation import (
    ReferenceImplementationResponse,
    ReferenceImplementationReviewRequest,
)
from app.services.reference_service import (
    ReferenceValidationError,
    TaskNotApprovedError,
    generate_reference_implementation,
    get_latest_reference_for_task,
    get_reference_by_id,
    review_reference_implementation,
)
from app.services.repository_service import get_repository
from app.services.task_service import get_task_by_id

router = APIRouter(tags=["Reference Implementations"])


@router.post(
    "/api/tasks/{task_db_id}/reference-implementation",
    response_model=ReferenceImplementationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reference_implementation(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> ReferenceImplementationResponse:
    """Generate and validate a reference implementation for an approved task."""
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
        ref = generate_reference_implementation(db=db, task=task, repo=repo)
    except TaskNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return ReferenceImplementationResponse.model_validate(ref)


@router.get(
    "/api/tasks/{task_db_id}/reference-implementation",
    response_model=ReferenceImplementationResponse,
)
def get_task_reference_implementation(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> ReferenceImplementationResponse:
    """Retrieve the latest reference implementation for human inspection."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )

    ref = get_latest_reference_for_task(db, task_db_id)
    if ref is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No reference implementation found for this task.",
        )
    return ReferenceImplementationResponse.model_validate(ref)


@router.patch(
    "/api/reference-implementations/{ref_id}/review",
    response_model=ReferenceImplementationResponse,
)
def review_reference(
    ref_id: int,
    payload: ReferenceImplementationReviewRequest,
    db: Session = Depends(get_db),
) -> ReferenceImplementationResponse:
    """Approve or reject a validated reference implementation."""
    ref = get_reference_by_id(db, ref_id)
    if ref is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reference implementation not found.",
        )

    try:
        updated = review_reference_implementation(db, ref, payload.status)
    except ReferenceValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return ReferenceImplementationResponse.model_validate(updated)
