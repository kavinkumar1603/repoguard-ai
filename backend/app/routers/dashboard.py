from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.agent_evaluation import AgentEvaluationRun
from app.models.analysis import RepositoryAnalysis
from app.models.benchmark_package import BenchmarkPackage
from app.models.evaluation_score import EvaluationScore
from app.models.execution_report import ExecutionReport
from app.models.reference_implementation import ReferenceImplementation
from app.models.repository import Repository
from app.models.security_report import SecurityQualityReport
from app.models.task import FeatureTask
from app.models.test_suite import TestSuite

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_dashboard_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return real-time aggregate metrics from PostgreSQL for the Overview Dashboard."""
    repos_total = db.scalar(select(func.count(Repository.id))) or 0
    repos_cloned = (
        db.scalar(
            select(func.count(Repository.id)).where(
                Repository.clone_status == "cloned"
            )
        )
        or 0
    )
    analyses_completed = (
        db.scalar(
            select(func.count(RepositoryAnalysis.id)).where(
                RepositoryAnalysis.status == "completed"
            )
        )
        or 0
    )
    tasks_total = db.scalar(select(func.count(FeatureTask.id))) or 0
    tasks_approved = (
        db.scalar(
            select(func.count(FeatureTask.id)).where(FeatureTask.status == "approved")
        )
        or 0
    )
    refs_approved = (
        db.scalar(
            select(func.count(ReferenceImplementation.id)).where(
                ReferenceImplementation.status == "approved"
            )
        )
        or 0
    )
    suites_approved = (
        db.scalar(
            select(func.count(TestSuite.id)).where(TestSuite.status == "approved")
        )
        or 0
    )
    agent_runs_total = db.scalar(select(func.count(AgentEvaluationRun.id))) or 0
    executions_total = db.scalar(select(func.count(ExecutionReport.id))) or 0
    security_reports_total = db.scalar(select(func.count(SecurityQualityReport.id))) or 0
    scores_total = db.scalar(select(func.count(EvaluationScore.id))) or 0
    packages_total = db.scalar(select(func.count(BenchmarkPackage.id))) or 0

    avg_score = db.scalar(select(func.avg(EvaluationScore.total_score)))
    recent_scores = list(
        db.scalars(
            select(EvaluationScore)
            .order_by(EvaluationScore.created_at.desc())
            .limit(5)
        ).all()
    )

    return {
        "counts": {
            "repositories_total": repos_total,
            "repositories_cloned": repos_cloned,
            "analyses_completed": analyses_completed,
            "tasks_total": tasks_total,
            "tasks_approved": tasks_approved,
            "references_approved": refs_approved,
            "test_suites_approved": suites_approved,
            "agent_runs_total": agent_runs_total,
            "executions_total": executions_total,
            "security_reports_total": security_reports_total,
            "scores_total": scores_total,
            "packages_total": packages_total,
        },
        "average_score": round(float(avg_score), 2) if avg_score is not None else None,
        "recent_scores": [
            {
                "id": s.id,
                "agent_run_id": s.agent_run_id,
                "task_id": s.task_id,
                "total_score": s.total_score,
                "critical_security_failure": s.critical_security_failure,
                "critical_regression_failure": s.critical_regression_failure,
                "created_at": s.created_at.isoformat(),
            }
            for s in recent_scores
        ],
    }
