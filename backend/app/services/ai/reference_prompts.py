import json
from pathlib import Path
from typing import Any

from app.models.task import FeatureTask

MAX_FILE_CHARS = 12_000

REFERENCE_SYSTEM_INSTRUCTION = """You are RepoGuard AI, a senior software engineer.
Generate a clean, minimal, working unified Git patch (`git diff` format) that implements
the approved feature-development task on top of the provided codebase.

Rules:
1. Output valid JSON matching the schema with `summary`, `patch`, and `expected_changed_files`.
2. `patch` MUST be a valid unified Git diff using `--- a/<path>` and `+++ b/<path>` headers
   (or `--- /dev/null` for new files) and accurate `@@ -line,count +line,count @@` hunks.
3. Only modify or add files necessary for the task; preserve all `unchanged_functionality`.
4. Do NOT modify `.env`, secrets, lockfiles, or `.git` files.
5. Follow the repository's existing frameworks, style, and error handling conventions."""


def collect_task_file_context(
    worktree_path: Path,
    relevant_files: list[str],
    manifest_files: list[str] | None = None,
) -> dict[str, str]:
    """Read relevant source files and dependency manifests from the isolated worktree."""
    root = worktree_path.resolve()
    paths_to_read: list[str] = []
    for p in [*relevant_files, *(manifest_files or [])]:
        cleaned = p.strip().lstrip("./")
        if cleaned and cleaned not in paths_to_read:
            paths_to_read.append(cleaned)

    contents: dict[str, str] = {}
    for rel_path in paths_to_read[:15]:
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            continue
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
            if len(text) > MAX_FILE_CHARS:
                text = text[:MAX_FILE_CHARS] + "\n... [truncated]"
            contents[rel_path] = text
        except OSError:
            continue

    return contents


def build_reference_patch_prompt(
    task: FeatureTask,
    file_contents: dict[str, str],
    analysis_report: dict[str, Any] | None,
) -> str:
    """Build the prompt for Gemini to generate a unified Git patch."""
    summary = (analysis_report or {}).get("summary", {})
    payload = {
        "task": {
            "task_id": task.task_id,
            "title": task.title,
            "description": task.description,
            "starting_commit_hash": task.starting_commit_hash,
            "functional_requirements": task.functional_requirements,
            "acceptance_criteria": task.acceptance_criteria,
            "edge_cases": task.edge_cases,
            "technical_constraints": task.technical_constraints,
            "relevant_files": task.relevant_files,
            "unchanged_functionality": task.unchanged_functionality,
            "expected_behavior": task.expected_behavior,
        },
        "repository_summary": summary,
        "source_files": file_contents,
    }
    return (
        "Generate a unified Git patch implementing the approved task below.\n\n"
        f"{json.dumps(payload, indent=2)}\n"
    )
