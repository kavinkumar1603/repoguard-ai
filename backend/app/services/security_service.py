from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_evaluation import AgentEvaluationRun
from app.models.repository import Repository
from app.models.security_report import SecurityQualityReport
from app.services.security_analyzer import (
    SECURITY_DISCLAIMER,
    compare_security_and_quality,
)
from app.services.worktree_service import (
    cleanup_worktree,
    create_isolated_worktree,
)


class SecurityAnalysisPreconditionError(ValueError):
    """Raised when an agent run is not ready for security analysis."""


def analyze_agent_run_security(
    db: Session,
    run: AgentEvaluationRun,
) -> SecurityQualityReport:
    """Compare original vs agent commits for security & code-quality findings."""
    if not run.agent_commit_hash or run.status != "ready_for_evaluation":
        raise SecurityAnalysisPreconditionError(
            "Agent run must have a valid commit ('ready_for_evaluation') before security analysis."
        )

    repo = db.get(Repository, run.repository_id)
    if repo is None or not repo.local_path:
        raise SecurityAnalysisPreconditionError(
            "Repository local workspace path is missing."
        )

    repo_path = Path(repo.local_path)
    orig_wt: Path | None = None
    agent_wt: Path | None = None

    report = SecurityQualityReport(
        agent_run_id=run.id,
        task_id=run.task_id,
        starting_commit_hash=run.starting_commit_hash,
        agent_commit_hash=run.agent_commit_hash,
        modified_files=run.modified_files or [],
        disclaimer=SECURITY_DISCLAIMER,
    )

    try:
        orig_wt = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=run.starting_commit_hash,
            worktree_name=f"sec_orig_{run.id}_{uuid4().hex[:6]}",
        )
        agent_wt = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=run.agent_commit_hash,
            worktree_name=f"sec_agent_{run.id}_{uuid4().hex[:6]}",
        )

        result = compare_security_and_quality(
            orig_wt=orig_wt,
            agent_wt=agent_wt,
            modified_files=run.modified_files or [],
            patch_text=run.agent_patch,
        )

        report.tools_used = result["tools_used"]
        report.added_dependencies = result["added_dependencies"]
        report.removed_dependencies = result["removed_dependencies"]
        report.auth_changes = result["auth_changes"]
        report.findings = result["findings"]
        report.newly_introduced_count = result["newly_introduced_count"]
        report.pre_existing_count = result["pre_existing_count"]
        report.inconclusive_count = result["inconclusive_count"]
        report.status = "completed"
    except Exception as exc:
        report.status = "failed"
        report.error_message = f"Security analysis failed: {exc}"
    finally:
        if orig_wt is not None:
            cleanup_worktree(repo_path, orig_wt)
        if agent_wt is not None:
            cleanup_worktree(repo_path, agent_wt)

    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def get_latest_security_report(
    db: Session, agent_run_id: int
) -> SecurityQualityReport | None:
    """Return the latest security & code-quality report for an agent run."""
    return db.scalar(
        select(SecurityQualityReport)
        .where(SecurityQualityReport.agent_run_id == agent_run_id)
        .order_by(
            SecurityQualityReport.created_at.desc(),
            SecurityQualityReport.id.desc(),
        )
    )
