import os
import shlex
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_evaluation import AgentEvaluationRun
from app.models.execution_report import ExecutionReport
from app.models.repository import Repository
from app.models.task import FeatureTask
from app.models.test_suite import TestSuite
from app.schemas.execution_report import ExecuteAgentRunRequest
from app.services.analysis_service import get_latest_analysis
from app.services.docker_executor import (
    ensure_base_image,
    execute_in_container,
    parse_test_counts,
    select_runtime_and_image,
    verify_docker_available,
)
from app.services.test_generation_service import get_latest_test_suite_for_task
from app.services.worktree_service import (
    cleanup_worktree,
    create_isolated_worktree,
)


class ExecutionPreconditionError(ValueError):
    """Raised when an agent run or test suite is not ready for Docker execution."""


def _build_container_test_cmd(framework: str, test_file: str) -> list[str]:
    fw = framework.lower().strip()
    if "pytest" in fw or test_file.endswith(".py"):
        return ["pytest", "-v", test_file]
    if "vitest" in fw:
        return ["npx", "vitest", "run", test_file]
    if "jest" in fw:
        return ["npx", "jest", test_file]
    return ["pytest", "-v", test_file]


def _parse_original_cmd(cmd_str: str) -> list[str] | None:
    parts = [p.strip() for p in cmd_str.split("&&")]
    exec_part = parts[-1]
    tokens = shlex.split(exec_part, posix=True)
    if not tokens:
        return None
    if tokens[0].lower() in {"pytest", "npm", "npx", "vitest", "jest"}:
        return tokens
    return None


def _write_suite_files_into_worktree(worktree_path: Path, suite: TestSuite) -> None:
    root = worktree_path.resolve()
    for rel_path, content in [
        (suite.functional_test_file, suite.functional_test_code),
        (suite.regression_test_file, suite.regression_test_code),
    ]:
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root):
            raise ExecutionPreconditionError(
                f"Test suite file escapes worktree: {rel_path}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def execute_agent_run_in_docker(
    db: Session,
    run: AgentEvaluationRun,
    req: ExecuteAgentRunRequest,
) -> ExecutionReport:
    """Execute an agent's commit and its approved test suites inside isolated Docker containers."""
    if run.status != "ready_for_evaluation" or not run.agent_commit_hash:
        raise ExecutionPreconditionError(
            "Agent run must be in 'ready_for_evaluation' status with a valid commit hash."
        )

    repo = db.get(Repository, run.repository_id)
    task = db.get(FeatureTask, run.task_id)
    if repo is None or task is None or not repo.local_path:
        raise ExecutionPreconditionError("Repository or task metadata is missing.")

    suite = get_latest_test_suite_for_task(db, task.id)
    if suite is None or not suite.validation_passed:
        raise ExecutionPreconditionError(
            "A validated test suite is required before executing agent implementations."
        )

    analysis = get_latest_analysis(db, repo.id)
    analysis_report = analysis.report_json if analysis else None

    verify_docker_available()
    _runtime, image_tag, dockerfile_path = select_runtime_and_image(analysis_report)
    ensure_base_image(image_tag, dockerfile_path)

    cpu_limit = req.cpu_limit or os.getenv("DOCKER_CPU_LIMIT", "1.0")
    memory_limit = req.memory_limit or os.getenv("DOCKER_MEMORY_LIMIT", "512m")

    report = ExecutionReport(
        agent_run_id=run.id,
        task_id=task.id,
        test_suite_id=suite.id,
        docker_image=image_tag,
        status="running",
    )

    repo_path = Path(repo.local_path)
    worktree_path: Path | None = None
    stdout_parts: list[str] = []
    stderr_parts: list[str] = []
    suite_details: dict[str, Any] = {}

    try:
        worktree_path = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=run.agent_commit_hash,
            worktree_name=f"exec_run_{run.id}_{uuid4().hex[:6]}",
        )
        _write_suite_files_into_worktree(worktree_path, suite)

        total_duration = 0
        total_passed = 0
        total_failed = 0
        total_errors = 0
        any_timeout = False

        # 1. Original repository tests
        orig_commands = (
            (analysis_report or {}).get("tests", {}).get("test_commands", [])
        )
        orig_passed = True
        if orig_commands:
            for idx, cmd_str in enumerate(orig_commands):
                argv = _parse_original_cmd(cmd_str)
                if argv is None:
                    continue
                res = execute_in_container(
                    container_name=f"rg_orig_{run.id}_{idx}_{uuid4().hex[:6]}",
                    image_tag=image_tag,
                    worktree_path=worktree_path,
                    command=argv,
                    timeout_seconds=req.timeout_seconds,
                    cpu_limit=cpu_limit,
                    memory_limit=memory_limit,
                )
                total_duration += res.duration_ms
                stdout_parts.append(f"[original:{cmd_str}]\n{res.stdout}".strip())
                if res.stderr:
                    stderr_parts.append(f"[original:{cmd_str}]\n{res.stderr}".strip())
                if res.timed_out:
                    any_timeout = True
                if not res.passed:
                    orig_passed = False
                p, f, e = parse_test_counts(f"{res.stdout}\n{res.stderr}")
                total_passed += p
                total_failed += f
                total_errors += e
                suite_details[f"original_{idx}"] = {
                    "command": cmd_str,
                    "passed": res.passed,
                    "timed_out": res.timed_out,
                    "duration_ms": res.duration_ms,
                }
        else:
            suite_details["original"] = {"skipped": True, "reason": "No original test commands"}

        # 2. Functional tests
        func_cmd = _build_container_test_cmd(suite.framework, suite.functional_test_file)
        func_res = execute_in_container(
            container_name=f"rg_func_{run.id}_{uuid4().hex[:6]}",
            image_tag=image_tag,
            worktree_path=worktree_path,
            command=func_cmd,
            timeout_seconds=req.timeout_seconds,
            cpu_limit=cpu_limit,
            memory_limit=memory_limit,
        )
        total_duration += func_res.duration_ms
        stdout_parts.append(f"[functional]\n{func_res.stdout}".strip())
        if func_res.stderr:
            stderr_parts.append(f"[functional]\n{func_res.stderr}".strip())
        if func_res.timed_out:
            any_timeout = True
        p, f, e = parse_test_counts(f"{func_res.stdout}\n{func_res.stderr}")
        total_passed += p
        total_failed += f
        total_errors += e
        suite_details["functional"] = {
            "file": suite.functional_test_file,
            "passed": func_res.passed,
            "timed_out": func_res.timed_out,
            "duration_ms": func_res.duration_ms,
        }

        # 3. Regression tests
        reg_cmd = _build_container_test_cmd(suite.framework, suite.regression_test_file)
        reg_res = execute_in_container(
            container_name=f"rg_reg_{run.id}_{uuid4().hex[:6]}",
            image_tag=image_tag,
            worktree_path=worktree_path,
            command=reg_cmd,
            timeout_seconds=req.timeout_seconds,
            cpu_limit=cpu_limit,
            memory_limit=memory_limit,
        )
        total_duration += reg_res.duration_ms
        stdout_parts.append(f"[regression]\n{reg_res.stdout}".strip())
        if reg_res.stderr:
            stderr_parts.append(f"[regression]\n{reg_res.stderr}".strip())
        if reg_res.timed_out:
            any_timeout = True
        p, f, e = parse_test_counts(f"{reg_res.stdout}\n{reg_res.stderr}")
        total_passed += p
        total_failed += f
        total_errors += e
        suite_details["regression"] = {
            "file": suite.regression_test_file,
            "passed": reg_res.passed,
            "timed_out": reg_res.timed_out,
            "duration_ms": reg_res.duration_ms,
        }

        report.original_tests_passed = orig_passed
        report.functional_tests_passed = func_res.passed
        report.regression_tests_passed = reg_res.passed
        report.passed_count = total_passed
        report.failed_count = total_failed
        report.error_count = total_errors
        report.duration_ms = total_duration
        report.stdout = "\n\n".join(p for p in stdout_parts if p)
        report.stderr = "\n\n".join(p for p in stderr_parts if p)
        report.suite_details = suite_details

        if any_timeout:
            report.status = "timeout"
            report.error_message = "One or more test suites timed out inside the container."
        elif orig_passed and func_res.passed and reg_res.passed:
            report.status = "passed"
        else:
            report.status = "failed"
    finally:
        if worktree_path is not None:
            cleanup_worktree(repo_path, worktree_path)

    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def get_latest_execution_report(
    db: Session, agent_run_id: int
) -> ExecutionReport | None:
    """Return the latest Docker execution report for an agent run."""
    return db.scalar(
        select(ExecutionReport)
        .where(ExecutionReport.agent_run_id == agent_run_id)
        .order_by(ExecutionReport.created_at.desc(), ExecutionReport.id.desc())
    )
