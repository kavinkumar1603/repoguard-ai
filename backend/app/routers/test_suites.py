from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.test_suite import TestSuiteResponse, TestSuiteReviewRequest
from app.services.repository_service import get_repository
from app.services.task_service import get_task_by_id
from app.services.test_generation_service import (
    TestGenerationPreconditionError,
    TestSuiteValidationError,
    generate_test_suite,
    get_latest_test_suite_for_task,
    get_test_suite_by_id,
    review_test_suite,
)

router = APIRouter(tags=["Automated Test Suites"])


@router.post(
    "/api/tasks/{task_db_id}/test-suite",
    response_model=TestSuiteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_test_suite(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> TestSuiteResponse:
    """Generate functional & regression tests and validate via dual worktrees and mutation testing."""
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
        suite = generate_test_suite(db=db, task=task, repo=repo)
    except TestGenerationPreconditionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return TestSuiteResponse.model_validate(suite)


@router.get(
    "/api/tasks/{task_db_id}/test-suite",
    response_model=TestSuiteResponse,
)
def get_task_test_suite(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> TestSuiteResponse:
    """Retrieve the latest generated test suite and validation results for a task."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )

    suite = get_latest_test_suite_for_task(db, task_db_id)
    if suite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No test suite found for this task.",
        )
    return TestSuiteResponse.model_validate(suite)


@router.patch(
    "/api/test-suites/{suite_id}/review",
    response_model=TestSuiteResponse,
)
def review_generated_test_suite(
    suite_id: int,
    payload: TestSuiteReviewRequest,
    db: Session = Depends(get_db),
) -> TestSuiteResponse:
    """Approve or reject a validated test suite."""
    suite = get_test_suite_by_id(db, suite_id)
    if suite is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Test suite not found.",
        )

    try:
        updated = review_test_suite(db, suite, payload.status)
    except TestSuiteValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return TestSuiteResponse.model_validate(updated)
