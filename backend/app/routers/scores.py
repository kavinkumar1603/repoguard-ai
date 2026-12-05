from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent_evaluation import AgentEvaluationRun
from app.schemas.evaluation_score import (
    ComputeScoreRequest,
    EvaluationScoreResponse,
)
from app.services.scoring_service import (
    ScoringPreconditionError,
    compute_and_store_score,
    get_latest_score_for_run,
    list_scores_for_task,
)
from app.services.task_service import get_task_by_id

router = APIRouter(tags=["Evaluation & Scoring"])


@router.post(
    "/api/agent-runs/{run_id}/score",
    response_model=EvaluationScoreResponse,
    status_code=status.HTTP_201_CREATED,
)
def score_agent_run(
    run_id: int,
    payload: ComputeScoreRequest | None = None,
    db: Session = Depends(get_db),
) -> EvaluationScoreResponse:
    """Calculate and store deterministic benchmark scores for an evaluated agent run."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    req = payload or ComputeScoreRequest()
    try:
        score = compute_and_store_score(db=db, run=run, weights=req.weights)
    except ScoringPreconditionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return EvaluationScoreResponse.model_validate(score)


@router.get(
    "/api/agent-runs/{run_id}/score",
    response_model=EvaluationScoreResponse,
)
def get_agent_run_score(
    run_id: int,
    db: Session = Depends(get_db),
) -> EvaluationScoreResponse:
    """Retrieve the latest evaluation score report for an agent run."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    score = get_latest_score_for_run(db, run_id)
    if score is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation score found for this agent run.",
        )
    return EvaluationScoreResponse.model_validate(score)


@router.get(
    "/api/tasks/{task_db_id}/scores",
    response_model=list[EvaluationScoreResponse],
)
def get_task_scores(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> list[EvaluationScoreResponse]:
    """List all evaluation scores for a task ordered by total score descending."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )
    scores = list_scores_for_task(db, task_db_id)
    return [EvaluationScoreResponse.model_validate(s) for s in scores]
