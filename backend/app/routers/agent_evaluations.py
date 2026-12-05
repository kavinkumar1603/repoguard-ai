from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.agent_evaluation import (
    AgentEvaluationRunResponse,
    AgentProviderInfo,
    AgentRunRequest,
)
from app.services.agent_evaluation_service import (
    list_agent_runs_for_task,
    run_coding_agent_on_task,
)
from app.services.agents import UnsupportedAgentProviderError, list_agent_providers
from app.services.reference_service import TaskNotApprovedError
from app.services.repository_service import get_repository
from app.services.task_service import get_task_by_id

router = APIRouter(tags=["AI Coding Agent Evaluation"])


@router.get("/api/agents/providers", response_model=list[AgentProviderInfo])
def get_available_agent_providers() -> list[AgentProviderInfo]:
    """List all registered AI coding agent provider adapters."""
    return list_agent_providers()


@router.post(
    "/api/tasks/{task_db_id}/agent-runs",
    response_model=AgentEvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def execute_agent_on_task(
    task_db_id: int,
    payload: AgentRunRequest | None = None,
    db: Session = Depends(get_db),
) -> AgentEvaluationRunResponse:
    """Run a configured coding agent in an isolated worktree on an approved task."""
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

    req = payload or AgentRunRequest()
    try:
        run = run_coding_agent_on_task(db=db, task=task, repo=repo, req=req)
    except TaskNotApprovedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except UnsupportedAgentProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return AgentEvaluationRunResponse.model_validate(run)


@router.get(
    "/api/tasks/{task_db_id}/agent-runs",
    response_model=list[AgentEvaluationRunResponse],
)
def get_task_agent_runs(
    task_db_id: int,
    db: Session = Depends(get_db),
) -> list[AgentEvaluationRunResponse]:
    """List all coding agent execution runs for a task."""
    task = get_task_by_id(db, task_db_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feature task not found.",
        )
    runs = list_agent_runs_for_task(db, task_db_id)
    return [AgentEvaluationRunResponse.model_validate(r) for r in runs]
