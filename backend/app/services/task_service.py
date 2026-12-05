from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.repository import Repository
from app.models.task import FeatureTask
from app.schemas.task import (
    FeatureTaskResponse,
    GeneratedTaskBatch,
    TaskGenerationResponse,
)
from app.services.ai import (
    SYSTEM_INSTRUCTION,
    GeminiService,
    build_feature_task_prompt,
    validate_generated_tasks,
)
from app.services.analysis_service import get_latest_analysis


class AnalysisRequiredError(ValueError):
    """Raised when task generation is requested before repository analysis completes."""


def generate_tasks_for_repository(
    db: Session,
    repo: Repository,
    max_tasks: int = 3,
    focus_area: str | None = None,
    gemini_service: GeminiService | None = None,
) -> TaskGenerationResponse:
    """Generate, validate, and persist AI feature tasks for a repository."""
    analysis = get_latest_analysis(db, repo.id)
    if analysis is None or analysis.status != "completed" or not analysis.report_json:
        raise AnalysisRequiredError(
            "Repository analysis must be completed before generating feature tasks."
        )

    starting_commit = (
        analysis.analyzed_commit_hash
        or repo.latest_commit_hash
        or repo.original_commit_hash
        or ""
    )
    if not starting_commit:
        raise AnalysisRequiredError("Repository is missing a starting commit hash.")

    existing_titles = list(
        db.scalars(
            select(FeatureTask.title).where(FeatureTask.repository_id == repo.id)
        ).all()
    )
    existing_count = db.scalar(
        select(func.count(FeatureTask.id)).where(FeatureTask.repository_id == repo.id)
    ) or 0

    prompt = build_feature_task_prompt(
        repo_owner=repo.owner,
        repo_name=repo.name,
        repo_url=repo.url,
        branch=repo.branch,
        commit_hash=starting_commit,
        analysis_report=analysis.report_json,
        existing_task_titles=existing_titles,
        max_tasks=max_tasks,
        focus_area=focus_area,
    )

    service = gemini_service or GeminiService()
    batch, usage = service.generate_structured(
        prompt=prompt,
        system_instruction=SYSTEM_INSTRUCTION,
        response_schema=GeneratedTaskBatch,
    )

    repo_root = Path(repo.local_path) if repo.local_path else None
    valid_candidates, rejected_reasons = validate_generated_tasks(
        candidates=batch.tasks,
        analysis_report=analysis.report_json,
        repo_root=repo_root,
        existing_titles=existing_titles,
    )

    persisted_tasks: list[FeatureTask] = []
    for idx, candidate in enumerate(valid_candidates, start=1):
        seq = existing_count + idx
        task_code = f"RG-{repo.id}-{seq:03d}-{uuid4().hex[:4].upper()}"
        task = FeatureTask(
            repository_id=repo.id,
            analysis_id=analysis.id,
            task_id=task_code,
            title=candidate.title,
            description=candidate.description,
            starting_commit_hash=starting_commit,
            functional_requirements=candidate.functional_requirements,
            acceptance_criteria=candidate.acceptance_criteria,
            edge_cases=candidate.edge_cases,
            technical_constraints=candidate.technical_constraints,
            relevant_files=candidate.relevant_files,
            unchanged_functionality=candidate.unchanged_functionality,
            expected_behavior=candidate.expected_behavior,
            estimated_complexity=candidate.estimated_complexity,
            status="pending_review",
            model_name=usage.model_name,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            total_tokens=usage.total_tokens,
        )
        db.add(task)
        persisted_tasks.append(task)

    db.commit()
    for task in persisted_tasks:
        db.refresh(task)

    return TaskGenerationResponse(
        tasks=[FeatureTaskResponse.model_validate(t) for t in persisted_tasks],
        rejected_count=len(rejected_reasons),
        rejected_reasons=rejected_reasons,
        usage=usage,
    )


def list_tasks_for_repository(db: Session, repo_id: int) -> list[FeatureTask]:
    """Return all generated tasks for a repository ordered newest first."""
    return list(
        db.scalars(
            select(FeatureTask)
            .where(FeatureTask.repository_id == repo_id)
            .order_by(FeatureTask.created_at.desc(), FeatureTask.id.desc())
        ).all()
    )


def get_task_by_id(db: Session, task_db_id: int) -> FeatureTask | None:
    """Fetch a single feature task by primary key."""
    return db.get(FeatureTask, task_db_id)


def update_task_review_status(
    db: Session, task: FeatureTask, new_status: str
) -> FeatureTask:
    """Update the review approval status of a feature task."""
    task.status = new_status
    db.commit()
    db.refresh(task)
    return task
