import json
from typing import Any

SYSTEM_INSTRUCTION = """You are RepoGuard AI, a senior software architect.
Your job is to propose realistic, achievable, and testable feature-development tasks
based strictly on the provided structured repository analysis.

Rules:
1. Do NOT propose features that already exist in the listed API endpoints, database models, or functions.
2. Only reference real file paths and modules present in the repository analysis.
3. Every functional requirement and acceptance criterion must be concrete and verifiable by automated tests.
4. Explicitly list edge cases, technical constraints, and existing functionality that must remain unchanged.
5. Never propose breaking changes to existing public APIs or task interfaces.
6. Return valid JSON matching the requested schema only."""


def build_feature_task_prompt(
    repo_owner: str,
    repo_name: str,
    repo_url: str,
    branch: str | None,
    commit_hash: str,
    analysis_report: dict[str, Any],
    existing_task_titles: list[str],
    max_tasks: int = 3,
    focus_area: str | None = None,
) -> str:
    """Build a compact, structured prompt from repository intelligence metadata."""
    summary = analysis_report.get("summary", {})
    structure = analysis_report.get("structure", {})
    dependencies = analysis_report.get("dependencies", {})
    entry_points = analysis_report.get("entry_points", [])
    api_endpoints = analysis_report.get("api_endpoints", [])
    database_models = analysis_report.get("database_models", [])
    symbols = analysis_report.get("symbols", {})
    tests = analysis_report.get("tests", {})

    file_paths = [f.get("path") for f in structure.get("files", [])][:120]
    function_summary = [
        f"{fn.get('file')}:{fn.get('name')}"
        for fn in symbols.get("functions", [])[:80]
    ]
    class_summary = [
        f"{cls.get('file')}:{cls.get('name')}"
        for cls in symbols.get("classes", [])[:50]
    ]

    context_payload = {
        "repository": {
            "owner": repo_owner,
            "name": repo_name,
            "url": repo_url,
            "branch": branch,
            "starting_commit_hash": commit_hash,
        },
        "architecture_summary": summary,
        "package_managers": dependencies.get("package_managers", []),
        "entry_points": entry_points,
        "existing_api_endpoints": api_endpoints,
        "existing_database_models": database_models,
        "existing_classes": class_summary,
        "existing_functions": function_summary,
        "existing_tests": tests,
        "repository_files": file_paths,
        "already_generated_task_titles": existing_task_titles,
    }

    focus_line = (
        f"\nFocus area requested by user: {focus_area.strip()}\n"
        if focus_area and focus_area.strip()
        else ""
    )

    return (
        f"Analyze the following structured repository metadata and generate {max_tasks} "
        f"distinct, realistic, and testable feature-development tasks.\n"
        f"{focus_line}\n"
        f"Structured Repository Context:\n"
        f"{json.dumps(context_payload, indent=2)}\n"
    )
