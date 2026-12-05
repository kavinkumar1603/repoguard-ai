import json
import os
import subprocess
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.reference_implementation import GeneratedPatchOutput  # noqa: E402
from app.schemas.task import (  # noqa: E402
    AIUsageSummary,
    GeneratedTaskBatch,
    GeneratedTaskCandidate,
)
from app.schemas.test_suite import (  # noqa: E402
    GeneratedTestCaseSpec,
    GeneratedTestSuiteOutput,
)
from app.services import analysis_service, repository_service  # noqa: E402
from app.services.agents import (  # noqa: E402
    AgentPatchResult,
    BaseCodingAgentAdapter,
    CodingAgentContext,
    register_agent_adapter,
)
from app.services.docker_executor import ContainerExecResult  # noqa: E402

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
def setup_e2e_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("REPOS_WORKSPACE_DIR", str(tmp_path / "repos"))
    monkeypatch.setenv("REPOS_WORKTREE_DIR", str(tmp_path / "worktrees"))
    monkeypatch.setenv("TASK_PACKAGES_DIR", str(tmp_path / "packages"))
    monkeypatch.setattr(repository_service, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(analysis_service, "SessionLocal", TestingSessionLocal)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)
    app.dependency_overrides.clear()
    TEST_ENGINE.dispose()
    db_file = Path("test_repoguard.db")
    if db_file.exists():
        db_file.unlink()


def _create_bare_origin_repo(tmp_path: Path) -> tuple[Path, str]:
    """Create a real local Git repository and bare origin to test real git clone."""
    work = tmp_path / "seed_work"
    work.mkdir(parents=True)
    (work / "requirements.txt").write_text("pytest>=8.0.0\n", encoding="utf-8")
    (work / "calculator.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    (work / "test_calculator.py").write_text(
        "from calculator import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "QA"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "qa@example.com"], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "add", "."], cwd=str(work), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=str(work), check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=str(work), check=True, capture_output=True, text=True
    ).stdout.strip()

    bare = tmp_path / "origin.git"
    subprocess.run(["git", "clone", "--bare", str(work), str(bare)], check=True, capture_output=True)
    return bare, sha


def test_full_14_step_repoguard_integration_workflow(tmp_path: Path):
    bare_origin, expected_sha = _create_bare_origin_repo(tmp_path)
    client = TestClient(app)

    # 1 & 2. Connect GitHub repository (mock URL validation & clone from local bare repo)
    def fake_clone(_canonical_url: str, destination: Path):
        subprocess.run(
            ["git", "clone", str(bare_origin), str(destination)],
            check=True,
            capture_output=True,
        )
        branch = subprocess.run(
            ["git", "-C", str(destination), "rev-parse", "--abbrev-ref", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        sha = subprocess.run(
            ["git", "-C", str(destination), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        return branch, sha

    with (
        patch("app.services.repository_service.verify_public_github_repo"),
        patch("app.services.repository_service.clone_repository", side_effect=fake_clone),
    ):
        repo_resp = client.post(
            "/api/repositories",
            json={"url": "https://github.com/qa-org/calculator-service"},
        )
    assert repo_resp.status_code == 201
    repo_id = repo_resp.json()["id"]

    repo_detail = client.get(f"/api/repositories/{repo_id}").json()
    assert repo_detail["clone_status"] == "cloned"
    assert repo_detail["original_commit_hash"] == expected_sha

    # 3. Analyze architecture and dependencies
    ana_post = client.post(f"/api/repositories/{repo_id}/analysis")
    assert ana_post.status_code == 202
    ana_get = client.get(f"/api/repositories/{repo_id}/analysis").json()
    assert ana_get["status"] == "completed"
    assert ana_get["report_json"]["summary"]["primary_language"] == "Python"
    assert "Pytest" in ana_get["report_json"]["tests"]["test_frameworks"]

    # 4 & 5. Generate and approve feature-development task
    fake_task_batch = GeneratedTaskBatch(
        tasks=[
            GeneratedTaskCandidate(
                title="Add safe_divide helper to calculator.py",
                description="Implement safe_divide(a, b) returning a / b and raising ValueError on zero divisor.",
                functional_requirements=["Add safe_divide(a: float, b: float) -> float in calculator.py."],
                acceptance_criteria=[
                    "safe_divide(10, 2) returns 5.0.",
                    "safe_divide(10, 0) raises ValueError.",
                ],
                edge_cases=["Zero divisor raises ValueError."],
                technical_constraints=["Preserve add() signature and behavior."],
                relevant_files=["calculator.py"],
                unchanged_functionality=["add(a, b) remains unchanged."],
                expected_behavior="calculator.py exports add and safe_divide.",
                estimated_complexity="low",
            )
        ]
    )
    usage = AIUsageSummary(model_name="gemini-2.5-flash", prompt_tokens=100, completion_tokens=80, total_tokens=180)
    with patch(
        "app.services.task_service.GeminiService.generate_structured",
        return_value=(fake_task_batch, usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        gen_task_resp = client.post(f"/api/repositories/{repo_id}/tasks/generate")
    assert gen_task_resp.status_code == 201
    task_id = gen_task_resp.json()["tasks"][0]["id"]

    assert (
        client.patch(f"/api/tasks/{task_id}/review", json={"status": "approved"}).status_code
        == 200
    )

    # 6 & 8. Generate and validate Reference Implementation
    ref_patch = (
        "--- a/calculator.py\n"
        "+++ b/calculator.py\n"
        "@@ -1,2 +1,8 @@\n"
        " def add(a: int, b: int) -> int:\n"
        "     return a + b\n"
        "+\n"
        "+\n"
        "+def safe_divide(a: float, b: float) -> float:\n"
        "+    if b == 0:\n"
        "+        raise ValueError('Cannot divide by zero')\n"
        "+    return a / b\n"
    )
    with patch(
        "app.services.reference_service.GeminiService.generate_structured",
        return_value=(
            GeneratedPatchOutput(
                summary="Added safe_divide(a, b) with zero-check.",
                patch=ref_patch,
                expected_changed_files=["calculator.py"],
            ),
            usage,
        ),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        ref_resp = client.post(f"/api/tasks/{task_id}/reference-implementation")
    assert ref_resp.status_code == 201
    ref_data = ref_resp.json()
    assert ref_data["validation_passed"] is True
    assert ref_data["original_tests_passed"] is True
    assert (
        client.patch(
            f"/api/reference-implementations/{ref_data['id']}/review",
            json={"status": "approved"},
        ).status_code
        == 200
    )

    # 7. Generate and approve functional & regression tests
    test_out = GeneratedTestSuiteOutput(
        framework="pytest",
        functional_test_file="tests/test_safe_divide_func.py",
        functional_test_code=(
            "import pytest\nfrom calculator import safe_divide\n\n"
            "def test_safe_divide():\n    assert safe_divide(10, 2) == 5.0\n\n"
            "def test_zero_divisor():\n    with pytest.raises(ValueError):\n        safe_divide(10, 0)\n"
        ),
        functional_test_cases=[
            GeneratedTestCaseSpec(name="test_safe_divide", category="normal", description="Divides numbers."),
            GeneratedTestCaseSpec(name="test_zero_divisor", category="edge_case", description="Zero raises ValueError."),
        ],
        regression_test_file="tests/test_add_reg.py",
        regression_test_code="from calculator import add\n\ndef test_add_reg():\n    assert add(4, 6) == 10\n",
        regression_test_cases=[
            GeneratedTestCaseSpec(name="test_add_reg", category="regression", description="Existing add works."),
        ],
    )
    with patch(
        "app.services.test_generation_service.GeminiService.generate_structured",
        return_value=(test_out, usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        suite_resp = client.post(f"/api/tasks/{task_id}/test-suite")
    assert suite_resp.status_code == 201
    suite_data = suite_resp.json()
    assert suite_data["validation_passed"] is True, suite_data
    assert suite_data["original_functional_failed"] is True
    assert suite_data["original_regression_passed"] is True
    assert suite_data["mutations_killed"] >= 1
    assert (
        client.patch(
            f"/api/test-suites/{suite_data['id']}/review",
            json={"status": "approved"},
        ).status_code
        == 200
    )

    # 9. Execute 2 AI coding agents independently (clean agent vs insecure agent)
    captured_ctxs: list[CodingAgentContext] = []

    def clean_agent(_self, ctx: CodingAgentContext) -> AgentPatchResult:
        captured_ctxs.append(ctx)
        return AgentPatchResult(
            summary="Clean implementation of safe_divide.",
            patch=ref_patch,
            expected_changed_files=["calculator.py"],
            model_name="gemini-2.5-flash",
            prompt_tokens=90,
            completion_tokens=45,
            total_tokens=135,
        )

    class InsecureMockAgent(BaseCodingAgentAdapter):
        provider_name = "insecure_mock"
        display_name = "Insecure Mock"
        default_model = "mock-v1"

        def generate_patch(self, context: CodingAgentContext) -> AgentPatchResult:
            captured_ctxs.append(context)
            return AgentPatchResult(
                summary="Uses eval on user input.",
                patch=(
                    "--- a/calculator.py\n"
                    "+++ b/calculator.py\n"
                    "@@ -1,2 +1,6 @@\n"
                    " def add(a: int, b: int) -> int:\n"
                    "     return a + b\n"
                    "+\n"
                    "+\n"
                    "+def safe_divide(a: float, b: float) -> float:\n"
                    "+    return eval(f'{a}/{b}')\n"
                ),
                expected_changed_files=["calculator.py"],
                model_name=self.model_name,
            )

    register_agent_adapter(InsecureMockAgent)

    with patch(
        "app.services.agents.gemini_adapter.GeminiCodingAgentAdapter.generate_patch",
        new=clean_agent,
    ):
        run1 = client.post(f"/api/tasks/{task_id}/agent-runs", json={"provider": "gemini"}).json()
    run2 = client.post(f"/api/tasks/{task_id}/agent-runs", json={"provider": "insecure_mock"}).json()

    assert run1["status"] == "ready_for_evaluation"
    assert run2["status"] == "ready_for_evaluation"
    assert run1["starting_commit_hash"] == expected_sha
    assert run2["starting_commit_hash"] == expected_sha
    # Zero leakage check
    for ctx in captured_ctxs:
        assert "test_safe_divide_func.py" not in repr(ctx)

    # 10. Execute both in Docker (mocking Docker container runner)
    with (
        patch("app.services.execution_service.verify_docker_available"),
        patch("app.services.execution_service.ensure_base_image"),
        patch(
            "app.services.execution_service.execute_in_container",
            side_effect=[
                ContainerExecResult(0, True, False, 100, "1 passed", ""),
                ContainerExecResult(0, True, False, 100, "2 passed", ""),
                ContainerExecResult(0, True, False, 100, "1 passed", ""),
                ContainerExecResult(0, True, False, 100, "1 passed", ""),
                ContainerExecResult(1, False, False, 100, "1 passed, 1 failed", ""),
                ContainerExecResult(0, True, False, 100, "1 passed", ""),
            ],
        ),
    ):
        exec1 = client.post(f"/api/agent-runs/{run1['id']}/execute").json()
        exec2 = client.post(f"/api/agent-runs/{run2['id']}/execute").json()
    assert exec1["status"] == "passed"
    assert exec2["status"] == "failed"

    # 11. Security & Code Quality Analysis (real Bandit + Ruff + pattern scanner)
    sec1 = client.post(f"/api/agent-runs/{run1['id']}/security-report").json()
    sec2 = client.post(f"/api/agent-runs/{run2['id']}/security-report").json()
    assert sec1["newly_introduced_count"] == 0
    assert sec2["newly_introduced_count"] >= 1  # eval() caught!

    # 12 & 13. Calculate Evaluation Scores & verify Leaderboard + Overview
    score1 = client.post(f"/api/agent-runs/{run1['id']}/score").json()
    score2 = client.post(f"/api/agent-runs/{run2['id']}/score").json()
    assert score1["total_score"] == 100.0
    assert score2["total_score"] < score1["total_score"]
    assert score2["critical_security_failure"] is True

    board = client.get(f"/api/tasks/{task_id}/scores").json()
    assert board[0]["agent_run_id"] == run1["id"]

    overview = client.get("/api/dashboard/overview").json()
    assert overview["counts"]["repositories_cloned"] == 1
    assert overview["counts"]["scores_total"] == 2

    # 14. Export Benchmark Task Package
    pkg = client.post(f"/api/tasks/{task_id}/package").json()
    assert pkg["validation_passed"] is True
    assert pkg["independent_execution_verified"] is True
    with zipfile.ZipFile(pkg["archive_path"], "r") as zf:
        assert "agent_visible/task.json" in zf.namelist()
        assert "evaluation_hidden/reference/reference.patch" in zf.namelist()
