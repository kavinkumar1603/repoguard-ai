from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.analysis import RepositoryAnalysis
from app.models.repository import Repository
from app.services.intelligence import analyze_repository


class RepositoryNotClonedError(ValueError):
    """Raised when analysis is requested before a repository is cloned."""


def start_repository_analysis(db: Session, repo: Repository) -> RepositoryAnalysis:
    """Create a pending/analyzing record and mark the repository as analyzing."""
    if repo.clone_status != "cloned" or not repo.local_path:
        raise RepositoryNotClonedError(
            "Repository must be cloned before starting analysis."
        )

    analysis = RepositoryAnalysis(
        repository_id=repo.id,
        status="analyzing",
        analyzed_commit_hash=repo.latest_commit_hash,
    )
    repo.analysis_status = "analyzing"
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def perform_analysis_task(analysis_id: int) -> None:
    """Background task to run the Repository Intelligence Engine and persist results."""
    db = SessionLocal()
    try:
        analysis = db.get(RepositoryAnalysis, analysis_id)
        if analysis is None:
            return

        repo = db.get(Repository, analysis.repository_id)
        if repo is None or not repo.local_path:
            analysis.status = "failed"
            analysis.error_message = "Repository or local workspace path not found."
            if repo is not None:
                repo.analysis_status = "failed"
            db.commit()
            return

        try:
            report = analyze_repository(Path(repo.local_path))
            analysis.report_json = report
            analysis.status = "completed"
            analysis.error_message = None
            repo.analysis_status = "completed"
        except Exception as exc:  # pragma: no cover - defensive fallback
            analysis.status = "failed"
            analysis.error_message = f"Repository analysis failed: {exc}"
            repo.analysis_status = "failed"

        db.commit()
    finally:
        db.close()


def get_latest_analysis(db: Session, repo_id: int) -> RepositoryAnalysis | None:
    """Return the most recent analysis record for a repository."""
    return db.scalar(
        select(RepositoryAnalysis)
        .where(RepositoryAnalysis.repository_id == repo_id)
        .order_by(RepositoryAnalysis.created_at.desc(), RepositoryAnalysis.id.desc())
    )
