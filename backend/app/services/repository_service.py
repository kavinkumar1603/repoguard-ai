from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.repository import Repository
from app.services.git_service import (
    RepositoryCloneError,
    build_repo_destination,
    clone_repository,
    get_controlled_workspace_root,
    parse_and_validate_github_url,
    verify_public_github_repo,
)


class DuplicateRepositoryError(ValueError):
    """Raised when a repository is already registered."""


def create_repository(db: Session, raw_url: str) -> Repository:
    """Validate, verify, and register a new public GitHub repository."""
    parsed = parse_and_validate_github_url(raw_url)

    existing = db.scalar(
        select(Repository).where(
            func.lower(Repository.url) == parsed.canonical_url.lower()
        )
    )
    if existing is not None:
        raise DuplicateRepositoryError(
            f"Repository '{parsed.owner}/{parsed.name}' is already connected."
        )

    verify_public_github_repo(parsed.canonical_url)

    destination = build_repo_destination(parsed.owner, parsed.name)

    repo = Repository(
        owner=parsed.owner,
        name=parsed.name,
        url=parsed.canonical_url,
        local_path=str(destination),
        clone_status="cloning",
        analysis_status="not_started",
    )
    db.add(repo)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateRepositoryError(
            f"Repository '{parsed.owner}/{parsed.name}' is already connected."
        ) from exc

    db.refresh(repo)
    return repo


def perform_clone_task(repo_id: int) -> None:
    """Background task to clone a repository and record its Git metadata."""
    db = SessionLocal()
    try:
        repo = db.get(Repository, repo_id)
        if repo is None:
            return

        if not repo.local_path:
            repo.clone_status = "failed"
            repo.error_message = "Missing local workspace path."
            db.commit()
            return

        try:
            branch, commit_hash = clone_repository(repo.url, Path(repo.local_path))
            repo.branch = branch
            repo.original_commit_hash = commit_hash
            repo.latest_commit_hash = commit_hash
            repo.clone_status = "cloned"
            repo.error_message = None
        except RepositoryCloneError as exc:
            repo.clone_status = "failed"
            repo.error_message = str(exc)
        except Exception as exc:  # pragma: no cover - defensive fallback
            repo.clone_status = "failed"
            repo.error_message = f"Unexpected error while cloning repository: {exc}"

        db.commit()
    finally:
        db.close()


def list_repositories(db: Session) -> list[Repository]:
    """Return all connected repositories ordered newest first."""
    return list(
        db.scalars(select(Repository).order_by(Repository.created_at.desc())).all()
    )


def get_repository(db: Session, repo_id: int) -> Repository | None:
    """Fetch a single repository by ID."""
    return db.get(Repository, repo_id)


def delete_repository(db: Session, repo: Repository) -> None:
    """Remove a repository record and its local cloned workspace directory."""
    import shutil

    local_path = repo.local_path
    db.delete(repo)
    db.commit()

    if local_path:
        workspace_root = get_controlled_workspace_root()
        target = Path(local_path).resolve()
        if target.exists() and target.is_relative_to(workspace_root) and target != workspace_root:
            shutil.rmtree(target, ignore_errors=True)
