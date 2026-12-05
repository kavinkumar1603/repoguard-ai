import json
from pathlib import Path
from typing import Any

from app.models.task import FeatureTask

MAX_SAMPLE_CHARS = 6_000

TEST_GEN_SYSTEM_INSTRUCTION = """You are RepoGuard AI's independent QA & Test Architect.
Generate TWO separate, comprehensive test files derived strictly from the task's
acceptance criteria, edge cases, and unchanged functionality — NOT from any implementation patch:

1. Functional Tests (`functional_test_file`, `functional_test_code`):
   - Verify all newly requested feature requirements and acceptance criteria.
   - Cover normal scenarios, invalid inputs, boundary conditions, auth/authz checks (where applicable),
     error handling, and edge cases.
2. Regression Tests (`regression_test_file`, `regression_test_code`):
   - Verify that previously existing functionality remains unchanged.
   - Cover existing API behavior, database operations, existing user workflows, and modules related to the change.

Rules:
- Use the repository's existing test framework and conventions.
- Create NEW test files (never overwrite existing test files).
- Every test must contain concrete, meaningful assertions; never write trivial `assert True` placeholders.
- Return valid JSON matching the requested schema."""


def collect_existing_test_samples(
    worktree_path: Path,
    test_files: list[str],
) -> dict[str, str]:
    """Read up to 3 existing test files to learn the repository's test patterns."""
    root = worktree_path.resolve()
    samples: dict[str, str] = {}
    for rel_path in test_files[:3]:
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            continue
        try:
            text = target.read_text(encoding="utf-8", errors="replace")
            if len(text) > MAX_SAMPLE_CHARS:
                text = text[:MAX_SAMPLE_CHARS] + "\n... [truncated]"
            samples[rel_path] = text
        except OSError:
            continue
    return samples


def build_test_generation_prompt(
    task: FeatureTask,
    framework: str,
    original_file_contents: dict[str, str],
    existing_test_samples: dict[str, str],
    existing_test_files: list[str],
) -> str:
    """Build an independent test-generation prompt from task requirements and original code."""
    payload = {
        "testing_framework": framework,
        "existing_test_files_do_not_overwrite": existing_test_files,
        "task_specification": {
            "task_id": task.task_id,
            "title": task.title,
            "description": task.description,
            "functional_requirements": task.functional_requirements,
            "acceptance_criteria": task.acceptance_criteria,
            "edge_cases": task.edge_cases,
            "technical_constraints": task.technical_constraints,
            "relevant_files": task.relevant_files,
            "unchanged_functionality": task.unchanged_functionality,
            "expected_behavior": task.expected_behavior,
        },
        "original_source_files": original_file_contents,
        "existing_test_patterns": existing_test_samples,
    }
    return (
        "Generate independent functional and regression test files for the task below.\n\n"
        f"{json.dumps(payload, indent=2)}\n"
    )
