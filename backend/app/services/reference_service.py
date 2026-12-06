import ast
import os
import shlex
import subprocess
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.reference_implementation import ReferenceImplementation
from app.models.repository import Repository
from app.models.task import FeatureTask
from app.schemas.reference_implementation import (
    GeneratedImplementationOutput,
    GeneratedPatchOutput,
)
from app.services.ai import (
    REFERENCE_SYSTEM_INSTRUCTION,
    GeminiService,
    build_reference_patch_prompt,
    collect_task_file_context,
)
from app.services.analysis_service import get_latest_analysis
from app.services.intelligence.ast_parser import _PARSERS
from app.services.worktree_service import (
    InvalidPatchError,
    WorktreeError,
    apply_and_commit_patch,
    build_unified_diff_from_file_changes,
    cleanup_worktree,
    create_isolated_worktree,
)


class TaskNotApprovedError(ValueError):
    """Raised when generating a reference implementation for an unapproved task."""


class ReferenceValidationError(ValueError):
    """Raised when trying to approve an unvalidated or failed reference implementation."""


def _parse_safe_test_command(cmd_str: str) -> tuple[Path | None, list[str]] | None:
    """Convert a known safe test command string into (optional_subdir, argv)."""
    parts = [p.strip() for p in cmd_str.split("&&")]
    subdir: Path | None = None
    exec_part = parts[-1]
    if len(parts) == 2 and parts[0].startswith("cd "):
        subdir = Path(parts[0][3:].strip())
    elif len(parts) > 2:
        return None

    tokens = shlex.split(exec_part, posix=(os.name != "nt"))
    if not tokens:
        return None

    executable = tokens[0].lower()
    if executable in {"pytest", "npm", "npx", "vitest", "jest"}:
        if os.name == "nt" and executable in {"npm", "npx"}:
            tokens[0] = f"{tokens[0]}.cmd"
        return subdir, tokens
    return None


def run_original_tests(
    worktree_path: Path, analysis_report: dict[str, Any] | None
) -> tuple[bool, str]:
    """Run detected repository test commands safely inside the isolated worktree."""
    test_commands = (
        (analysis_report or {}).get("tests", {}).get("test_commands", [])
    )
    if not test_commands:
        return True, "No original test commands detected in repository analysis."

    outputs: list[str] = []
    all_passed = True
    root = worktree_path.resolve()

    for cmd_str in test_commands:
        parsed = _parse_safe_test_command(cmd_str)
        if parsed is None:
            outputs.append(f"Skipped unrecognized command: {cmd_str}")
            continue

        subdir, argv = parsed
        cwd = (root / subdir).resolve() if subdir else root
        if not cwd.is_relative_to(root) or not cwd.exists():
            outputs.append(f"Skipped invalid working directory for command: {cmd_str}")
            continue

        try:
            res = subprocess.run(
                argv,
                cwd=str(cwd),
                shell=False,
                capture_output=True,
                text=True,
                timeout=120,
            )
            outputs.append(
                f"$ {cmd_str} (exit={res.returncode})\n{res.stdout}\n{res.stderr}".strip()
            )
            if res.returncode != 0:
                all_passed = False
        except (subprocess.TimeoutExpired, OSError) as exc:
            outputs.append(f"$ {cmd_str} failed: {exc}")
            all_passed = False

    return all_passed, "\n\n".join(outputs)


def validate_reference_changes(
    worktree_path: Path,
    changed_files: list[str],
    original_tests_passed: bool,
) -> tuple[bool, dict[str, Any]]:
    """Validate changed files syntax and test status inside the reference worktree."""
    syntax_errors: list[str] = []
    checked_files: list[str] = []
    root = worktree_path.resolve()

    for rel_path in changed_files:
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            continue

        ext = target.suffix.lower()
        checked_files.append(rel_path)

        if ext == ".py":
            try:
                ast.parse(target.read_text(encoding="utf-8"))
            except (SyntaxError, OSError) as exc:
                syntax_errors.append(f"{rel_path}: {exc}")
        elif ext in _PARSERS:
            try:
                tree = _PARSERS[ext].parse(target.read_bytes())
                if tree.root_node.has_error:
                    syntax_errors.append(f"{rel_path}: syntax parse error detected")
            except OSError as exc:
                syntax_errors.append(f"{rel_path}: {exc}")

    passed = bool(changed_files) and len(syntax_errors) == 0 and original_tests_passed
    details = {
        "changed_files_count": len(changed_files),
        "checked_files": checked_files,
        "syntax_errors": syntax_errors,
        "original_tests_passed": original_tests_passed,
    }
    return passed, details


def generate_reference_implementation(
    db: Session,
    task: FeatureTask,
    repo: Repository,
    gemini_service: GeminiService | None = None,
) -> ReferenceImplementation:
    """Generate, apply, test, validate, and store a reference implementation."""
    if task.status != "approved":
        raise TaskNotApprovedError(
            "Task must be approved before generating a reference implementation."
        )
    if not repo.local_path:
        raise WorktreeError("Repository local workspace path is missing.")

    analysis = get_latest_analysis(db, repo.id)
    analysis_report = analysis.report_json if analysis else None
    manifest_files = [
        m.get("file")
        for m in (analysis_report or {}).get("dependencies", {}).get("manifests", [])
        if isinstance(m, dict) and m.get("file")
    ]

    ref = ReferenceImplementation(
        task_id=task.id,
        repository_id=repo.id,
        starting_commit_hash=task.starting_commit_hash,
        changed_files=[],
        original_tests_passed=False,
        validation_passed=False,
        status="pending_review",
    )

    repo_path = Path(repo.local_path)
    worktree_path: Path | None = None
    try:
        worktree_path = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=task.starting_commit_hash,
            worktree_name=f"repo_{repo.id}_task_{task.id}",
        )

        file_contents = collect_task_file_context(
            worktree_path=worktree_path,
            relevant_files=task.relevant_files,
            manifest_files=manifest_files,
        )
        prompt = build_reference_patch_prompt(
            task=task,
            file_contents=file_contents,
            analysis_report=analysis_report,
        )

        service = gemini_service or GeminiService()
        patch_out, usage = service.generate_structured(
            prompt=prompt,
            system_instruction=REFERENCE_SYSTEM_INSTRUCTION,
            response_schema=GeneratedImplementationOutput,
        )

        ref.model_name = usage.model_name
        ref.prompt_tokens = usage.prompt_tokens
        ref.completion_tokens = usage.completion_tokens
        ref.total_tokens = usage.total_tokens
        ref.implementation_summary = patch_out.summary

        if isinstance(patch_out, GeneratedPatchOutput):
            patch_text = patch_out.patch
        else:
            patch_text = build_unified_diff_from_file_changes(
                worktree_path=worktree_path,
                file_changes=patch_out.file_changes,
            )

        ref.patch_content = patch_text

        ref_commit, changed_files = apply_and_commit_patch(
            worktree_path=worktree_path,
            patch_text=patch_text,
            commit_message=f"ref({task.task_id}): {task.title}",
        )
        ref.reference_commit_hash = ref_commit
        ref.changed_files = changed_files

        tests_ok, test_output = run_original_tests(worktree_path, analysis_report)
        ref.original_tests_passed = tests_ok
        ref.test_output = test_output

        val_ok, val_details = validate_reference_changes(
            worktree_path=worktree_path,
            changed_files=changed_files,
            original_tests_passed=tests_ok,
        )
        ref.validation_passed = val_ok
        ref.validation_details = val_details
        ref.status = "pending_review" if val_ok else "failed"
        if not val_ok:
            ref.error_message = "Reference implementation failed validation checks."
    except (InvalidPatchError, WorktreeError) as exc:
        ref.status = "failed"
        ref.error_message = str(exc)
    except Exception as exc:
        ref.status = "failed"
        ref.error_message = f"Reference implementation generation failed: {exc}"
    finally:
        if worktree_path is not None:
            cleanup_worktree(repo_path, worktree_path)

    db.add(ref)
    db.commit()
    db.refresh(ref)
    return ref


def get_latest_reference_for_task(
    db: Session, task_id: int
) -> ReferenceImplementation | None:
    """Return the most recent reference implementation for a task."""
    return db.scalar(
        select(ReferenceImplementation)
        .where(ReferenceImplementation.task_id == task_id)
        .order_by(
            ReferenceImplementation.created_at.desc(),
            ReferenceImplementation.id.desc(),
        )
    )


def get_reference_by_id(
    db: Session, ref_id: int
) -> ReferenceImplementation | None:
    """Fetch a reference implementation by primary key."""
    return db.get(ReferenceImplementation, ref_id)


def review_reference_implementation(
    db: Session, ref: ReferenceImplementation, new_status: str
) -> ReferenceImplementation:
    """Approve or reject a reference implementation, requiring validation before approval."""
    if new_status == "approved" and not ref.validation_passed:
        raise ReferenceValidationError(
            "Cannot approve a reference implementation that has not passed validation."
        )
    ref.status = new_status
    db.commit()
    db.refresh(ref)
    return ref
