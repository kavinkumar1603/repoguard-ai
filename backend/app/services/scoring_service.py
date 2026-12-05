from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_evaluation import AgentEvaluationRun
from app.models.evaluation_score import EvaluationScore
from app.models.task import FeatureTask
from app.schemas.evaluation_score import ScoringWeights
from app.services.analysis_service import get_latest_analysis
from app.services.execution_service import get_latest_execution_report
from app.services.scoring_engine import compute_deterministic_score
from app.services.security_service import get_latest_security_report


class ScoringPreconditionError(ValueError):
    """Raised when execution or security reports are missing before scoring."""


def compute_and_store_score(
    db: Session,
    run: AgentEvaluationRun,
    weights: ScoringWeights | None = None,
) -> EvaluationScore:
    """Compute deterministic score from execution and security reports and store in DB."""
    task = db.get(FeatureTask, run.task_id)
    if task is None:
        raise ScoringPreconditionError("Associated feature task not found.")

    exec_report = get_latest_execution_report(db, run.id)
    if exec_report is None:
        raise ScoringPreconditionError(
            "Docker execution report is required before computing the score."
        )

    sec_report = get_latest_security_report(db, run.id)
    if sec_report is None:
        raise ScoringPreconditionError(
            "Security & code-quality report is required before computing the score."
        )

    analysis = get_latest_analysis(db, run.repository_id)
    analysis_report = analysis.report_json if analysis else None

    result = compute_deterministic_score(
        run=run,
        task=task,
        exec_report=exec_report,
        sec_report=sec_report,
        analysis_report=analysis_report,
        weights=weights,
    )

    score = EvaluationScore(
        agent_run_id=run.id,
        task_id=task.id,
        execution_report_id=exec_report.id,
        security_report_id=sec_report.id,
        feature_correctness_score=result.feature_correctness_score,
        regression_safety_score=result.regression_safety_score,
        security_score=result.security_score,
        architecture_consistency_score=result.architecture_consistency_score,
        code_change_efficiency_score=result.code_change_efficiency_score,
        total_score=result.total_score,
        critical_security_failure=result.critical_security_failure,
        critical_regression_failure=result.critical_regression_failure,
        weights_used=result.weights_used,
        explanations=result.explanations,
        scoring_evidence=result.scoring_evidence,
    )
    db.add(score)
    db.commit()
    db.refresh(score)
    return score


def get_latest_score_for_run(
    db: Session, agent_run_id: int
) -> EvaluationScore | None:
    """Return the most recent evaluation score for an agent run."""
    return db.scalar(
        select(EvaluationScore)
        .where(EvaluationScore.agent_run_id == agent_run_id)
        .order_by(
            EvaluationScore.created_at.desc(),
            EvaluationScore.id.desc(),
        )
    )


def list_scores_for_task(db: Session, task_id: int) -> list[EvaluationScore]:
    """Return all evaluation scores for a task ordered highest total_score first."""
    return list(
        db.scalars(
            select(EvaluationScore)
            .where(EvaluationScore.task_id == task_id)
            .order_by(EvaluationScore.total_score.desc(), EvaluationScore.id.desc())
        ).all()
    )
