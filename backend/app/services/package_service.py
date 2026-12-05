import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.benchmark_package import BenchmarkPackage
from app.models.reference_implementation import ReferenceImplementation
from app.models.repository import Repository
from app.models.task import FeatureTask
from app.models.test_suite import TestSuite
from app.services.analysis_service import get_latest_analysis
from app.services.mutation_service import run_single_test_file
from app.services.reference_service import get_latest_reference_for_task
from app.services.test_generation_service import get_latest_test_suite_for_task
from app.services.worktree_service import (
    InvalidPatchError,
    WorktreeError,
    apply_and_commit_patch,
    cleanup_worktree,
    create_isolated_worktree,
)

DEFAULT_PACKAGES_DIR = Path(__file__).resolve().parents[3] / "task_packages"


class PackagePreconditionError(ValueError):
    """Raised when task, reference, or test suite approvals are missing."""


def get_packages_dir() -> Path:
    configured = os.getenv("TASK_PACKAGES_DIR")
    root = Path(configured).expanduser().resolve() if configured else DEFAULT_PACKAGES_DIR
    root.mkdir(parents=True, exist_ok=True)
    return root


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _verify_package_independently(
    repo_path: Path,
    starting_commit: str,
    patch_content: str,
    framework: str,
    func_file: str,
    func_code: str,
    reg_file: str,
    reg_code: str,
) -> tuple[bool, dict[str, Any]]:
    """Verify in an isolated worktree that the exported package executes cleanly."""
    worktree_path: Path | None = None
    try:
        worktree_path = create_isolated_worktree(
            repo_path=repo_path,
            commit_hash=starting_commit,
            worktree_name=f"pkg_verify_{uuid4().hex[:8]}",
        )
        ref_commit, changed = apply_and_commit_patch(
            worktree_path=worktree_path,
            patch_text=patch_content,
            commit_message="pkg-verify",
        )

        root = worktree_path.resolve()
        for rel, content in [(func_file, func_code), (reg_file, reg_code)]:
            target = (root / rel).resolve()
            if not target.is_relative_to(root):
                return False, {"error": f"Unsafe test path: {rel}"}
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        func_ok, _ = run_single_test_file(worktree_path, framework, func_file)
        reg_ok, _ = run_single_test_file(worktree_path, framework, reg_file)
        return (func_ok and reg_ok), {
            "verified_commit": ref_commit,
            "changed_files": changed,
            "functional_tests_passed": func_ok,
            "regression_tests_passed": reg_ok,
        }
    except (InvalidPatchError, WorktreeError, OSError) as exc:
        return False, {"error": str(exc)}
    finally:
        if worktree_path is not None:
            cleanup_worktree(repo_path, worktree_path)


def generate_benchmark_package(
    db: Session,
    task: FeatureTask,
    repo: Repository,
) -> BenchmarkPackage:
    """Build, validate, and export a reproducible benchmark task package ZIP."""
    if task.status != "approved":
        raise PackagePreconditionError("Task must be approved before exporting a package.")

    ref: ReferenceImplementation | None = get_latest_reference_for_task(db, task.id)
    if ref is None or ref.status != "approved" or not ref.validation_passed or not ref.patch_content:
        raise PackagePreconditionError(
            "An approved, validated reference implementation with a patch is required."
        )

    suite: TestSuite | None = get_latest_test_suite_for_task(db, task.id)
    if suite is None or suite.status != "approved" or not suite.validation_passed:
        raise PackagePreconditionError(
            "An approved, validated test suite is required before exporting a package."
        )

    analysis = get_latest_analysis(db, repo.id)
    analysis_report = analysis.report_json if analysis else {}
    summary = analysis_report.get("summary", {})
    dependencies = analysis_report.get("dependencies", {})
    tests_meta = analysis_report.get("tests", {})

    # 1. Exact task interface mapping (agent_visible/task.json)
    task_payload = {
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
        "estimated_complexity": task.estimated_complexity,
    }

    execution_instructions = {
        "framework": suite.framework,
        "original_test_commands": tests_meta.get("test_commands", []),
        "checkout_commands": [
            f"git clone {repo.url} repo",
            "cd repo",
            f"git checkout {task.starting_commit_hash}",
        ],
        "functional_test_file": suite.functional_test_file,
        "regression_test_file": suite.regression_test_file,
    }

    repository_payload = {
        "url": repo.url,
        "owner": repo.owner,
        "name": repo.name,
        "branch": repo.branch,
        "starting_commit_hash": task.starting_commit_hash,
        "primary_language": summary.get("primary_language"),
        "languages": summary.get("languages", {}),
        "frameworks": summary.get("frameworks", []),
        "dependencies": dependencies,
        "execution_instructions": execution_instructions,
    }

    readme_md = (
        f"# RepoGuard AI Benchmark Task: {task.task_id}\n\n"
        f"**Title:** {task.title}\n\n"
        f"## Reproducible Repository Setup\n\n"
        f"```bash\n"
        f"git clone {repo.url} repo\n"
        f"cd repo\n"
        f"git checkout {task.starting_commit_hash}\n"
        f"```\n\n"
        f"## Environment & Framework\n\n"
        f"- Primary Language: {summary.get('primary_language') or 'Unknown'}\n"
        f"- Frameworks: {', '.join(summary.get('frameworks', [])) or 'None'}\n"
        f"- Test Framework: {suite.framework}\n"
    )

    reference_meta = {
        "starting_commit_hash": ref.starting_commit_hash,
        "reference_commit_hash": ref.reference_commit_hash,
        "changed_files": ref.changed_files,
        "implementation_summary": ref.implementation_summary,
        "original_tests_passed": ref.original_tests_passed,
        "validation_passed": ref.validation_passed,
    }

    tests_meta_payload = {
        "framework": suite.framework,
        "functional_test_file": suite.functional_test_file,
        "functional_test_cases": suite.functional_test_cases,
        "regression_test_file": suite.regression_test_file,
        "regression_test_cases": suite.regression_test_cases,
    }

    validation_evidence = {
        "reference_validation": {
            "original_tests_passed": ref.original_tests_passed,
            "validation_passed": ref.validation_passed,
            "validation_details": ref.validation_details,
        },
        "test_suite_validation": {
            "reference_functional_passed": suite.reference_functional_passed,
            "reference_regression_passed": suite.reference_regression_passed,
            "original_functional_failed": suite.original_functional_failed,
            "original_regression_passed": suite.original_regression_passed,
            "mutations_total": suite.mutations_total,
            "mutations_killed": suite.mutations_killed,
            "mutation_score": suite.mutation_score,
            "mutation_results": suite.mutation_results,
        },
    }

    # Verify independent execution if local repo exists
    indep_ok = False
    indep_details: dict[str, Any] = {"skipped": True}
    if repo.local_path and Path(repo.local_path).exists():
        indep_ok, indep_details = _verify_package_independently(
            repo_path=Path(repo.local_path),
            starting_commit=task.starting_commit_hash,
            patch_content=ref.patch_content,
            framework=suite.framework,
            func_file=suite.functional_test_file,
            func_code=suite.functional_test_code,
            reg_file=suite.regression_test_file,
            reg_code=suite.regression_test_code,
        )

    files_to_pack: dict[str, bytes] = {
        "agent_visible/task.json": json.dumps(task_payload, indent=2).encode("utf-8"),
        "agent_visible/repository.json": json.dumps(repository_payload, indent=2).encode("utf-8"),
        "agent_visible/README.md": readme_md.encode("utf-8"),
        "evaluation_hidden/reference/reference.patch": ref.patch_content.encode("utf-8"),
        "evaluation_hidden/reference/metadata.json": json.dumps(reference_meta, indent=2).encode("utf-8"),
        f"evaluation_hidden/tests/functional/{suite.functional_test_file}": suite.functional_test_code.encode("utf-8"),
        f"evaluation_hidden/tests/regression/{suite.regression_test_file}": suite.regression_test_code.encode("utf-8"),
        "evaluation_hidden/tests/metadata.json": json.dumps(tests_meta_payload, indent=2).encode("utf-8"),
        "evaluation_hidden/validation_evidence.json": json.dumps(validation_evidence, indent=2).encode("utf-8"),
    }

    file_checksums = {
        path: _sha256_bytes(content) for path, content in sorted(files_to_pack.items())
    }

    hidden_isolated = all(
        not p.startswith("agent_visible/")
        for p in files_to_pack
        if "reference" in p or "evaluation_hidden" in p
    )
    all_interface_fields_present = all(bool(task_payload.get(k)) for k in task_payload)

    validation_report = {
        "schema_version": "1.0.0",
        "all_task_interface_fields_present": all_interface_fields_present,
        "hidden_tests_and_reference_isolated": hidden_isolated,
        "reference_validation_passed": ref.validation_passed,
        "test_suite_validation_passed": suite.validation_passed,
        "independent_execution_verified": indep_ok,
        "independent_execution_details": indep_details,
        "file_count": len(files_to_pack) + 1,
    }
    validation_passed = (
        all_interface_fields_present
        and hidden_isolated
        and ref.validation_passed
        and suite.validation_passed
        and indep_ok
    )

    package_code = f"{task.task_id}-{uuid4().hex[:6].upper()}"
    manifest = {
        "package_code": package_code,
        "schema_version": "1.0.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "task_id": task.task_id,
        "starting_commit_hash": task.starting_commit_hash,
        "checksums": file_checksums,
        "validation_report": validation_report,
    }
    files_to_pack["manifest.json"] = json.dumps(manifest, indent=2).encode("utf-8")

    packages_dir = get_packages_dir()
    archive_path = (packages_dir / f"{package_code}.zip").resolve()
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arc_name, raw_bytes in sorted(files_to_pack.items()):
            zf.writestr(arc_name, raw_bytes)

    archive_sha256 = _sha256_bytes(archive_path.read_bytes())

    pkg = BenchmarkPackage(
        task_id=task.id,
        repository_id=repo.id,
        reference_implementation_id=ref.id,
        test_suite_id=suite.id,
        package_code=package_code,
        archive_path=str(archive_path),
        archive_sha256=archive_sha256,
        package_manifest=manifest,
        validation_passed=validation_passed,
        independent_execution_verified=indep_ok,
        validation_report=validation_report,
        status="ready" if validation_passed else "validation_failed",
    )
    db.add(pkg)
    db.commit()
    db.refresh(pkg)
    return pkg


def get_latest_package_for_task(
    db: Session, task_id: int
) -> BenchmarkPackage | None:
    """Return the most recent benchmark package for a task."""
    return db.scalar(
        select(BenchmarkPackage)
        .where(BenchmarkPackage.task_id == task_id)
        .order_by(BenchmarkPackage.created_at.desc(), BenchmarkPackage.id.desc())
    )


def get_package_by_id(db: Session, package_id: int) -> BenchmarkPackage | None:
    """Fetch a benchmark package by primary key."""
    return db.get(BenchmarkPackage, package_id)
