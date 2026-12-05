import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.reference_implementation import ReferenceImplementation
from app.models.repository import Repository
from app.models.task import FeatureTask
from app.models.test_suite import TestSuite
from app.schemas.test_suite import GeneratedTestSuiteOutput
from app.services.ai import (
    TEST_GEN_SYSTEM_INSTRUCTION,
    GeminiService,
    build_test_generation_prompt,
    collect_existing_test_samples,
    collect_task_file_context,
)
from app.services.analysis_service import get_latest_analysis
from app.services.mutation_service import run_mutation_testing, run_single_test_file
from app.services.reference_service import get_latest_reference_for_task
from app.services.worktree_service import (
    WorktreeError,
    cleanup_worktree,
    create_isolated_worktree,
)

_ASSERTION_RE = re.compile(r"\b(assert|expect|raises|should|toEqual|toBe)\b")


class TestGenerationPreconditionError(ValueError):
    """Raised when task or reference implementation preconditions are not met."""


class TestSuiteValidationError(ValueError):
    """Raised when attempting to approve an unvalidated or invalid test suite."""


def _detect_framework(analysis_report: dict[str, Any] | None) -> str:
    test_frameworks = (
        (analysis_report or {}).get("tests", {}).get("test_frameworks", [])
    )
    if test_frameworks:
        return str(test_frameworks[0]).lower()
    primary = str((analysis_report or {}).get("summary", {}).get("primary_language", "")).lower()
    if "python" in primary:
        return "pytest"
    if "typescript" in primary or "javascript" in primary:
        return "vitest"
    return "pytest"


def _write_test_files(
    worktree_path: Path,
    func_file: str,
    func_code: str,
    reg_file: str,
    reg_code: str,
) -> None:
    root = worktree_path.resolve()
    for rel_path, content in [(func_file, func_code), (reg_file, reg_code)]:
        target = (root / rel_path).resolve()
        if not target.is_relative_to(root):
            raise TestSuiteValidationError(f"Test file escapes worktree: {rel_path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def _validate_generated_test_code(
    output: GeneratedTestSuiteOutput, existing_test_files: list[str]
) -> None:
    existing_set = {p.strip().lstrip("./") for p in existing_test_files}
    if output.functional_test_file in existing_set:
        raise TestSuiteValidationError(
            f"Functional test file '{output.functional_test_file}' would overwrite an existing test."
        )
    if output.regression_test_file in existing_set:
        raise TestSuiteValidationError(
            f"Regression test file '{output.regression_test_file}' would overwrite an existing test."
        )
    if output.functional_test_file == output.regression_test_file:
        raise TestSuiteValidationError(
            "Functional and regression test files must be separate files."
        )
    if not _ASSERTION_RE.search(output.functional_test_code):
        raise TestSuiteValidationError(
            "Functional test code contains no recognizable assertions."
        )
    if not _ASSERTION_RE.search(output.regression_test_code):
        raise TestSuiteValidationError(
            "Regression test code contains no recognizable assertions."
        )


def generate_test_suite(
    db: Session,
    task: FeatureTask,
    repo: Repository,
    gemini_service: GeminiService | None = None,
) -> TestSuite:
    """Generate independent functional & regression tests and validate via dual worktrees + mutation testing."""
    if task.status != "approved":
        raise TestGenerationPreconditionError(
            "Task must be approved before generating tests."
        )
    if not repo.local_path:
        raise WorktreeError("Repository local workspace path is missing.")

    ref: ReferenceImplementation | None = get_latest_reference_for_task(db, task.id)
    if ref is None or not ref.reference_commit_hash or not ref.validation_passed:
        raise TestGenerationPreconditionError(
            "A validated reference implementation is required before generating tests."
        )

    analysis = get_latest_analysis(db, repo.id)
    analysis_report = analysis.report_json if analysis else None
    existing_test_files = (
        (analysis_report or {}).get("tests", {}).get("test_files", [])
    )
    framework = _detect_framework(analysis_report)

    repo_path = Path(repo.local_path)
    orig_wt: Path | None = None
    ref_wt: Path | None = None

    suite = TestSuite(
        task_id=task.id,
        repository_id=repo.id,
        starting_commit_hash=task.starting_commit_hash,
        reference_commit_hash=ref.reference_commit_hash,
        framework=framework,
        functional_test_file="",
        functional_test_code="",
        functional_test_cases=[],
        regression_test_file="",
        regression_test_code="",
        regression_test_cases=[],
        status="pending_review",
    )

    try:
        orig_wt = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=task.starting_commit_hash,
            worktree_name=f"test_orig_repo_{repo.id}_task_{task.id}",
        )
        ref_wt = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=ref.reference_commit_hash,
            worktree_name=f"test_ref_repo_{repo.id}_task_{task.id}",
        )

        # Gather ONLY original source files & existing test samples (never the reference patch!)
        original_file_contents = collect_task_file_context(
            worktree_path=orig_wt,
            relevant_files=task.relevant_files,
        )
        existing_test_samples = collect_existing_test_samples(
            worktree_path=orig_wt,
            test_files=existing_test_files,
        )

        prompt = build_test_generation_prompt(
            task=task,
            framework=framework,
            original_file_contents=original_file_contents,
            existing_test_samples=existing_test_samples,
            existing_test_files=existing_test_files,
        )

        service = gemini_service or GeminiService()
        generated, usage = service.generate_structured(
            prompt=prompt,
            system_instruction=TEST_GEN_SYSTEM_INSTRUCTION,
            response_schema=GeneratedTestSuiteOutput,
        )

        suite.model_name = usage.model_name
        suite.prompt_tokens = usage.prompt_tokens
        suite.completion_tokens = usage.completion_tokens
        suite.total_tokens = usage.total_tokens
        suite.framework = generated.framework
        suite.functional_test_file = generated.functional_test_file
        suite.functional_test_code = generated.functional_test_code
        suite.functional_test_cases = [
            tc.model_dump() for tc in generated.functional_test_cases
        ]
        suite.regression_test_file = generated.regression_test_file
        suite.regression_test_code = generated.regression_test_code
        suite.regression_test_cases = [
            tc.model_dump() for tc in generated.regression_test_cases
        ]

        _validate_generated_test_code(generated, existing_test_files)

        # 1. Write tests to reference worktree and run
        _write_test_files(
            ref_wt,
            generated.functional_test_file,
            generated.functional_test_code,
            generated.regression_test_file,
            generated.regression_test_code,
        )
        ref_func_ok, ref_func_log = run_single_test_file(
            ref_wt, generated.framework, generated.functional_test_file
        )
        ref_reg_ok, ref_reg_log = run_single_test_file(
            ref_wt, generated.framework, generated.regression_test_file
        )

        # 2. Write tests to original worktree and run (functional MUST fail, regression MUST pass)
        _write_test_files(
            orig_wt,
            generated.functional_test_file,
            generated.functional_test_code,
            generated.regression_test_file,
            generated.regression_test_code,
        )
        orig_func_ok, orig_func_log = run_single_test_file(
            orig_wt, generated.framework, generated.functional_test_file
        )
        orig_reg_ok, orig_reg_log = run_single_test_file(
            orig_wt, generated.framework, generated.regression_test_file
        )

        # 3. Run controlled mutation testing against reference worktree
        mut_total, mut_killed, mut_score, mut_results = run_mutation_testing(
            worktree_path=ref_wt,
            framework=generated.framework,
            functional_test_file=generated.functional_test_file,
            target_files=ref.changed_files or task.relevant_files,
        )

        suite.reference_functional_passed = ref_func_ok
        suite.reference_regression_passed = ref_reg_ok
        suite.original_functional_failed = not orig_func_ok
        suite.original_regression_passed = orig_reg_ok
        suite.mutations_total = mut_total
        suite.mutations_killed = mut_killed
        suite.mutation_score = mut_score
        suite.mutation_results = mut_results
        suite.execution_logs = {
            "reference_functional": ref_func_log,
            "reference_regression": ref_reg_log,
            "original_functional": orig_func_log,
            "original_regression": orig_reg_log,
        }

        all_valid = (
            ref_func_ok
            and ref_reg_ok
            and (not orig_func_ok)
            and orig_reg_ok
            and (mut_total == 0 or mut_killed > 0)
        )
        suite.validation_passed = all_valid
        suite.status = "pending_review" if all_valid else "failed"
        if not all_valid:
            reasons: list[str] = []
            if not ref_func_ok:
                reasons.append("Functional tests failed on reference implementation.")
            if not ref_reg_ok:
                reasons.append("Regression tests failed on reference implementation.")
            if orig_func_ok:
                reasons.append(
                    "Functional tests unexpectedly passed on original repository (did not detect missing feature)."
                )
            if not orig_reg_ok:
                reasons.append("Regression tests failed on original repository.")
            if mut_total > 0 and mut_killed == 0:
                reasons.append("Mutation testing killed 0 mutants.")
            suite.error_message = " ".join(reasons)
    except (TestSuiteValidationError, WorktreeError) as exc:
        suite.status = "failed"
        suite.validation_passed = False
        suite.error_message = str(exc)
    except Exception as exc:
        suite.status = "failed"
        suite.validation_passed = False
        suite.error_message = f"Test suite generation failed: {exc}"
    finally:
        if orig_wt is not None:
            cleanup_worktree(repo_path, orig_wt)
        if ref_wt is not None:
            cleanup_worktree(repo_path, ref_wt)

    db.add(suite)
    db.commit()
    db.refresh(suite)
    return suite


def get_latest_test_suite_for_task(db: Session, task_id: int) -> TestSuite | None:
    """Return the most recent test suite for a task."""
    return db.scalar(
        select(TestSuite)
        .where(TestSuite.task_id == task_id)
        .order_by(TestSuite.created_at.desc(), TestSuite.id.desc())
    )


def get_test_suite_by_id(db: Session, suite_id: int) -> TestSuite | None:
    """Fetch a test suite by primary key."""
    return db.get(TestSuite, suite_id)


def review_test_suite(
    db: Session, suite: TestSuite, new_status: str
) -> TestSuite:
    """Approve or reject a test suite, requiring validation before approval."""
    if new_status == "approved" and not suite.validation_passed:
        raise TestSuiteValidationError(
            "Cannot approve a test suite that has not passed dual-worktree validation."
        )
    suite.status = new_status
    db.commit()
    db.refresh(suite)
    return suite
