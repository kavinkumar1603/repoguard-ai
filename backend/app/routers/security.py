from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent_evaluation import AgentEvaluationRun
from app.schemas.security_report import SecurityQualityReportResponse
from app.services.security_service import (
    SecurityAnalysisPreconditionError,
    analyze_agent_run_security,
    get_latest_security_report,
)

router = APIRouter(tags=["Security & Code Quality"])


@router.post(
    "/api/agent-runs/{run_id}/security-report",
    response_model=SecurityQualityReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_security_analysis(
    run_id: int,
    db: Session = Depends(get_db),
) -> SecurityQualityReportResponse:
    """Run static security & code-quality analysis comparing original and agent commits."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    try:
        report = analyze_agent_run_security(db=db, run=run)
    except SecurityAnalysisPreconditionError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return SecurityQualityReportResponse.model_validate(report)


@router.get(
    "/api/agent-runs/{run_id}/security-report",
    response_model=SecurityQualityReportResponse,
)
def get_security_report(
    run_id: int,
    db: Session = Depends(get_db),
) -> SecurityQualityReportResponse:
    """Retrieve the latest security & code-quality report for an agent run."""
    run = db.get(AgentEvaluationRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent evaluation run not found.",
        )

    report = get_latest_security_report(db, run_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No security report found for this agent run.",
        )
    return SecurityQualityReportResponse.model_validate(report)
