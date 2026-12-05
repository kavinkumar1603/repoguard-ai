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
from app.models.analysis import RepositoryAnalysis  # noqa: E402
from app.models.reference_implementation import ReferenceImplementation  # noqa: E402
from app.models.repository import Repository  # noqa: E402
from app.models.task import FeatureTask  # noqa: E402
from app.models.test_suite import TestSuite  # noqa: E402
from app.services.agents import (  # noqa: E402
    AgentPatchResult,
    AgentTimeoutError,
    BaseCodingAgentAdapter,
    CodingAgentContext,
    register_agent_adapter,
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
    (repo_dir / "app.py").write_text(
        "def greet(name: str) -> str:\n    return f'Hello, {name}'\n",
        encoding="utf-8",
    )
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
        ["git", "commit", "-m", "initial commit"],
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


def test_agent_evaluation_workflow_and_context_isolation(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    orig_sha = _init_git_repo(repo_dir)

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="py-app",
        url="https://github.com/sample/py-app",
        branch="main",
        original_commit_hash=orig_sha,
        latest_commit_hash=orig_sha,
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
        analyzed_commit_hash=orig_sha,
        report_json={
            "summary": {"primary_language": "Python", "frameworks": []},
            "dependencies": {"manifests": []},
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-AGENT",
        title="Add shout helper",
        description="Add shout(name) returning uppercase greeting.",
        starting_commit_hash=orig_sha,
        functional_requirements=["Add shout(name: str) -> str in app.py."],
        acceptance_criteria=["shout('Bob') returns 'HELLO, BOB!'."],
        edge_cases=["Empty string returns 'HELLO, !'."],
        technical_constraints=["Preserve greet()."],
        relevant_files=["app.py"],
        unchanged_functionality=["greet() remains unchanged."],
        expected_behavior="app.py exports shout().",
        estimated_complexity="low",
        status="approved",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    # Seed reference implementation and hidden test suite to verify NO leakage
    secret_ref_marker = "SECRET_REFERENCE_ONLY_MARKER"
    secret_test_marker = "SECRET_HIDDEN_TEST_MARKER"
    db.add(
        ReferenceImplementation(
            task_id=task.id,
            repository_id=repo.id,
            starting_commit_hash=orig_sha,
            reference_commit_hash="d" * 40,
            patch_content=secret_ref_marker,
            changed_files=["app.py"],
            original_tests_passed=True,
            validation_passed=True,
            status="approved",
        )
    )
    db.add(
        TestSuite(
            task_id=task.id,
            repository_id=repo.id,
            starting_commit_hash=orig_sha,
            reference_commit_hash="d" * 40,
            framework="pytest",
            functional_test_file="tests/test_hidden.py",
            functional_test_code=secret_test_marker,
            functional_test_cases=[],
            regression_test_file="tests/test_reg.py",
            regression_test_code="assert True",
            regression_test_cases=[],
            validation_passed=True,
            status="approved",
        )
    )
    db.commit()
    task_id = task.id
    db.close()

    client = TestClient(app)

    # 1. List providers
    prov_resp = client.get("/api/agents/providers")
    assert prov_resp.status_code == 200
    assert any(p["provider"] == "gemini" for p in prov_resp.json())

    # 2. Unsupported provider rejected
    bad_prov = client.post(
        f"/api/tasks/{task_id}/agent-runs",
        json={"provider": "unknown_provider"},
    )
    assert bad_prov.status_code == 400

    # 3. Execute Gemini adapter and verify sanitized context & isolated commit
    captured_contexts: list[CodingAgentContext] = []

    def fake_generate_patch(_self, context: CodingAgentContext) -> AgentPatchResult:
        captured_contexts.append(context)
        return AgentPatchResult(
            summary="Implemented shout(name) helper in app.py.",
            patch=(
                "--- a/app.py\n"
                "+++ b/app.py\n"
                "@@ -1,2 +1,6 @@\n"
                " def greet(name: str) -> str:\n"
                "     return f'Hello, {name}'\n"
                "+\n"
                "+\n"
                "+def shout(name: str) -> str:\n"
                "+    return f'HELLO, {name.upper()}!'\n"
            ),
            expected_changed_files=["app.py"],
            model_name="gemini-2.5-flash",
            prompt_tokens=110,
            completion_tokens=55,
            total_tokens=165,
        )

    with patch(
        "app.services.agents.gemini_adapter.GeminiCodingAgentAdapter.generate_patch",
        new=fake_generate_patch,
    ):
        run_resp = client.post(
            f"/api/tasks/{task_id}/agent-runs",
            json={"provider": "gemini", "temperature": 0.1, "timeout_seconds": 60},
        )

    assert run_resp.status_code == 201
    run_data = run_resp.json()
    assert run_data["status"] == "ready_for_evaluation"
    assert run_data["starting_commit_hash"] == orig_sha
    assert run_data["agent_commit_hash"] is not None
    assert run_data["agent_commit_hash"] != orig_sha
    assert run_data["modified_files"] == ["app.py"]
    assert run_data["total_tokens"] == 165
    assert run_data["execution_time_ms"] is not None

    # Verify zero leakage of reference patch or hidden tests
    ctx = captured_contexts[0]
    serialized_ctx = repr(ctx)
    assert secret_ref_marker not in serialized_ctx
    assert secret_test_marker not in serialized_ctx
    assert "app.py" in ctx.allowed_file_contents

    # Verify original repo HEAD is untouched
    current_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert current_head == orig_sha

    # 4. Timeout handling
    with patch(
        "app.services.agents.gemini_adapter.GeminiCodingAgentAdapter.generate_patch",
        side_effect=AgentTimeoutError("Timed out after 10s."),
    ):
        timeout_resp = client.post(
            f"/api/tasks/{task_id}/agent-runs",
            json={"provider": "gemini", "timeout_seconds": 10},
        )
    assert timeout_resp.status_code == 201
    assert timeout_resp.json()["status"] == "timeout"

    # 5. Extensibility: register custom adapter
    class CustomMockAdapter(BaseCodingAgentAdapter):
        provider_name = "mock_custom"
        display_name = "Mock Custom"
        default_model = "custom-v1"

        def generate_patch(self, context: CodingAgentContext) -> AgentPatchResult:
            return AgentPatchResult(
                summary="Invalid patch test",
                patch="not a valid diff",
                expected_changed_files=["app.py"],
                model_name=self.model_name,
            )

    register_agent_adapter(CustomMockAdapter)
    bad_patch_resp = client.post(
        f"/api/tasks/{task_id}/agent-runs",
        json={"provider": "mock_custom"},
    )
    assert bad_patch_resp.status_code == 201
    assert bad_patch_resp.json()["status"] == "invalid_patch"

    # 6. List runs
    list_resp = client.get(f"/api/tasks/{task_id}/agent-runs")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 3
