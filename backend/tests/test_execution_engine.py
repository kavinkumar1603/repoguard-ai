import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agent_evaluation import AgentEvaluationRun  # noqa: E402
from app.models.analysis import RepositoryAnalysis  # noqa: E402
from app.models.repository import Repository  # noqa: E402
from app.models.task import FeatureTask  # noqa: E402
from app.models.test_suite import TestSuite  # noqa: E402
from app.services.docker_executor import (  # noqa: E402
    ContainerExecResult,
    DockerUnavailableError,
    build_docker_run_args,
    execute_in_container,
    parse_test_counts,
)

TEST_ENGINE = create_engine(
    "sqlite:///./test_repoguard.db",
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("REPOS_WORKTREE_DIR", str(tmp_path / "worktrees"))
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)
    app.dependency_overrides.clear()
    TEST_ENGINE.dispose()
    db_file = Path("test_repoguard.db")
    if db_file.exists():
        db_file.unlink()


def _init_git_repo(repo_dir: Path) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "app.py").write_text("def greet(): return 'hi'\n", encoding="utf-8")
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "initial"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def test_docker_run_args_enforce_security_hardening(tmp_path: Path):
    args = build_docker_run_args(
        container_name="rg_test_1",
        image_tag="repoguard-exec-python:latest",
        worktree_path=tmp_path,
        command=["pytest", "-v"],
        cpu_limit="1.0",
        memory_limit="512m",
    )
    joined = " ".join(args)
    assert "--user 10001:10001" in joined
    assert "--network=none" in joined
    assert "--cap-drop=ALL" in joined
    assert "--security-opt=no-new-privileges:true" in joined
    assert "--read-only" in joined
    assert "--pids-limit=128" in joined
    assert "docker.sock" not in joined


def test_execute_in_container_strips_secrets_and_handles_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-gemini-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://secret:pass@localhost/db")

    captured_envs: list[dict[str, str]] = []

    def fake_subprocess_run(*args, **kwargs):
        captured_envs.append(kwargs.get("env", {}))
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=5)

    with (
        patch("app.services.docker_executor.subprocess.run", side_effect=fake_subprocess_run),
        patch("app.services.docker_executor.force_remove_container") as mock_rm,
    ):
        res = execute_in_container(
            container_name="rg_timeout_test",
            image_tag="repoguard-exec-python:latest",
            worktree_path=tmp_path,
            command=["pytest"],
            timeout_seconds=5,
        )

    assert res.timed_out is True
    assert res.exit_code == 124
    assert res.passed is False
    mock_rm.assert_called_once_with("rg_timeout_test")
    assert "GEMINI_API_KEY" not in captured_envs[0]
    assert "DATABASE_URL" not in captured_envs[0]


def test_parse_test_counts():
    assert parse_test_counts("5 passed, 1 failed, 2 errors in 0.42s") == (5, 1, 2)
    assert parse_test_counts("Tests  4 passed (4)") == (4, 0, 0)


def test_execution_api_workflow(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    sha = _init_git_repo(repo_dir)

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="py-app",
        url="https://github.com/sample/py-app",
        branch="main",
        original_commit_hash=sha,
        latest_commit_hash=sha,
        local_path=str(repo_dir),
        clone_status="cloned",
        analysis_status="completed",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    analysis = RepositoryAnalysis(
        repository_id=repo.id,
        status="completed",
        analyzed_commit_hash=sha,
        report_json={
            "summary": {"primary_language": "Python"},
            "tests": {"test_commands": ["pytest"]},
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-EXEC",
        title="Add feature",
        description="Feature description for execution test.",
        starting_commit_hash=sha,
        functional_requirements=["Req 1"],
        acceptance_criteria=["AC 1 is verifiable"],
        edge_cases=["Edge 1"],
        technical_constraints=["Constraint 1"],
        relevant_files=["app.py"],
        unchanged_functionality=["greet() unchanged"],
        expected_behavior="Works cleanly.",
        estimated_complexity="low",
        status="approved",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    suite = TestSuite(
        task_id=task.id,
        repository_id=repo.id,
        starting_commit_hash=sha,
        reference_commit_hash=sha,
        framework="pytest",
        functional_test_file="tests/test_func.py",
        functional_test_code="def test_f(): assert True\n",
        functional_test_cases=[],
        regression_test_file="tests/test_reg.py",
        regression_test_code="def test_r(): assert True\n",
        regression_test_cases=[],
        validation_passed=True,
        status="approved",
    )
    db.add(suite)
    db.commit()

    run = AgentEvaluationRun(
        task_id=task.id,
        repository_id=repo.id,
        provider="gemini",
        model_name="gemini-2.5-flash",
        starting_commit_hash=sha,
        agent_commit_hash=sha,
        modified_files=["app.py"],
        status="ready_for_evaluation",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    run_id = run.id
    db.close()

    client = TestClient(app)

    # 1. Docker unavailable returns 503
    with patch(
        "app.services.execution_service.verify_docker_available",
        side_effect=DockerUnavailableError("Docker daemon not running"),
    ):
        unavail_resp = client.post(f"/api/agent-runs/{run_id}/execute")
    assert unavail_resp.status_code == 503

    # 2. Successful Docker execution
    fake_results = [
        ContainerExecResult(0, True, False, 120, "1 passed in 0.1s", ""),
        ContainerExecResult(0, True, False, 150, "2 passed in 0.1s", ""),
        ContainerExecResult(0, True, False, 110, "1 passed in 0.1s", ""),
    ]
    with (
        patch("app.services.execution_service.verify_docker_available"),
        patch("app.services.execution_service.ensure_base_image"),
        patch(
            "app.services.execution_service.execute_in_container",
            side_effect=fake_results,
        ),
    ):
        exec_resp = client.post(f"/api/agent-runs/{run_id}/execute")

    assert exec_resp.status_code == 201
    report = exec_resp.json()
    assert report["status"] == "passed"
    assert report["original_tests_passed"] is True
    assert report["functional_tests_passed"] is True
    assert report["regression_tests_passed"] is True
    assert report["passed_count"] == 4
    assert report["failed_count"] == 0
    assert report["duration_ms"] == 380
    assert report["docker_image"] == "repoguard-exec-python:latest"

    # 3. Retrieve stored execution report
    get_resp = client.get(f"/api/agent-runs/{run_id}/execution-report")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == report["id"]
