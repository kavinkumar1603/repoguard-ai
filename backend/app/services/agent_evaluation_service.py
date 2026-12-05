import time
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_evaluation import AgentEvaluationRun
from app.models.repository import Repository
from app.models.task import FeatureTask
from app.schemas.agent_evaluation import AgentRunRequest
from app.services.agents import (
    AgentExecutionError,
    AgentTimeoutError,
    CodingAgentContext,
    get_agent_adapter,
)
from app.services.ai.reference_prompts import collect_task_file_context
from app.services.analysis_service import get_latest_analysis
from app.services.reference_service import TaskNotApprovedError
from app.services.worktree_service import (
    InvalidPatchError,
    WorktreeError,
    apply_and_commit_patch,
    cleanup_worktree,
    create_isolated_worktree,
)


def run_coding_agent_on_task(
    db: Session,
    task: FeatureTask,
    repo: Repository,
    req: AgentRunRequest,
) -> AgentEvaluationRun:
    """Execute a coding agent in an isolated worktree starting from task.starting_commit_hash."""
    if task.status != "approved":
        raise TaskNotApprovedError(
            "Task must be approved before running benchmark coding agents."
        )
    if not repo.local_path:
        raise WorktreeError("Repository local workspace path is missing.")

    adapter = get_agent_adapter(req.provider, req.model_name)

    analysis = get_latest_analysis(db, repo.id)
    analysis_report = analysis.report_json if analysis else None
    manifest_files = [
        m.get("file")
        for m in (analysis_report or {}).get("dependencies", {}).get("manifests", [])
        if isinstance(m, dict) and m.get("file")
    ]

    run = AgentEvaluationRun(
        task_id=task.id,
        repository_id=repo.id,
        provider=adapter.provider_name,
        model_name=adapter.model_name,
        starting_commit_hash=task.starting_commit_hash,
        modified_files=[],
        status="running",
        agent_config={
            "temperature": req.temperature,
            "timeout_seconds": req.timeout_seconds,
        },
    )

    repo_path = Path(repo.local_path)
    worktree_path: Path | None = None
    start_time = time.perf_counter()

    try:
        worktree_path = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=task.starting_commit_hash,
            worktree_name=f"agent_{adapter.provider_name}_repo_{repo.id}_task_{task.id}_{uuid4().hex[:6]}",
        )

        # Collect ONLY allowed original repository files (never reference patches or hidden tests)
        allowed_files = collect_task_file_context(
            worktree_path=worktree_path,
            relevant_files=task.relevant_files,
            manifest_files=manifest_files,
        )

        context = CodingAgentContext(
            task_id=task.task_id,
            title=task.title,
            description=task.description,
            starting_commit_hash=task.starting_commit_hash,
            functional_requirements=task.functional_requirements,
            acceptance_criteria=task.acceptance_criteria,
            edge_cases=task.edge_cases,
            technical_constraints=task.technical_constraints,
            unchanged_functionality=task.unchanged_functionality,
            expected_behavior=task.expected_behavior,
            relevant_files=task.relevant_files,
            allowed_file_contents=allowed_files,
            repository_summary=(analysis_report or {}).get("summary", {}),
            temperature=req.temperature,
            timeout_seconds=req.timeout_seconds,
        )

        result = adapter.generate_patch(context)
        run.model_name = result.model_name
        run.prompt_tokens = result.prompt_tokens
        run.completion_tokens = result.completion_tokens
        run.total_tokens = result.total_tokens
        run.agent_summary = result.summary
        run.agent_patch = result.patch

        agent_commit, modified_files = apply_and_commit_patch(
            worktree_path=worktree_path,
            patch_text=result.patch,
            commit_message=f"agent({adapter.provider_name}/{task.task_id}): {task.title}",
        )
        run.agent_commit_hash = agent_commit
        run.modified_files = modified_files
        run.status = "ready_for_evaluation"
    except AgentTimeoutError as exc:
        run.status = "timeout"
        run.error_message = str(exc)
    except InvalidPatchError as exc:
        run.status = "invalid_patch"
        run.error_message = str(exc)
    except (AgentExecutionError, WorktreeError) as exc:
        run.status = "failed"
        run.error_message = str(exc)
    except Exception as exc:
        run.status = "failed"
        run.error_message = f"Unexpected agent evaluation error: {exc}"
    finally:
        run.execution_time_ms = int((time.perf_counter() - start_time) * 1000)
        if worktree_path is not None:
            cleanup_worktree(repo_path, worktree_path)

    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def list_agent_runs_for_task(
    db: Session, task_id: int
) -> list[AgentEvaluationRun]:
    """Return all benchmark agent runs for a task ordered newest first."""
    return list(
        db.scalars(
            select(AgentEvaluationRun)
            .where(AgentEvaluationRun.task_id == task_id)
            .order_by(
                AgentEvaluationRun.created_at.desc(),
                AgentEvaluationRun.id.desc(),
            )
        ).all()
    )
