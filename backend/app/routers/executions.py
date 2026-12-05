from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent_evaluation import AgentEvaluationRun
from app.schemas.execution_report import (
    ExecuteAgentRunRequest,
    ExecutionReportResponse,
)
from app.services.docker_executor import DockerUnavailableError
from app.services.execution_service import (
    ExecutionPreconditionError,
    execute_agent_run_in_docker,
    get_latest_execution_report,
)

router = APIRouter(tags=["Docker Execution Engine"])


@router.post(
    "/api/agent-runs/{run_id}/execute",
    response_model=ExecutionReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def execute_agent_run(
    run_id: int,
    payload: ExecuteAgentRunRequest | None = None,
    db: Session = Depends(get_db),
) -> ExecutionReportResponse:
    """Execute an AI agent's implementation and tests inside an isolated Docker container."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    req = payload or ExecuteAgentRunRequest()
    try:
        report = execute_agent_run_in_docker(db=db, run=run, req=req)
    except ExecutionPreconditionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except DockerUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return ExecutionReportResponse.model_validate(report)


@router.get(
    "/api/agent-runs/{run_id}/execution-report",
    response_model=ExecutionReportResponse,
)
def get_agent_execution_report(
    run_id: int,
    db: Session = Depends(get_db),
) -> ExecutionReportResponse:
    """Retrieve the latest Docker execution report for an agent run."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    report = get_latest_execution_report(db, run_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No execution report found for this agent run.",
        )
    return ExecutionReportResponse.model_validate(report)
