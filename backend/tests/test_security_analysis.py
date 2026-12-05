import os
import subprocess
from pathlib import Path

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


def _init_repo_with_agent_commit(repo_dir: Path) -> tuple[str, str, str]:
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "requirements.txt").write_text("fastapi>=0.115.0\n", encoding="utf-8")
    (repo_dir / "legacy.py").write_text(
        "import os\n\ndef run_legacy():\n    os.system('echo legacy')\n",
        encoding="utf-8",
    )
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
        ["git", "commit", "-m", "original commit"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    orig_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    subprocess.run(
        ["git", "checkout", "-b", "agent-branch"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    (repo_dir / "requirements.txt").write_text(
        "fastapi>=0.115.0\nrequests>=2.32.0\n",
        encoding="utf-8",
    )
    (repo_dir / "app.py").write_text(
        "import subprocess\n\n"
        "API_KEY = 'sk_live_1234567890abcdef'\n\n"
        "def check_auth_token(token: str) -> bool:\n"
        "    return token == API_KEY\n\n"
        "def run_cmd(cmd: str) -> None:\n"
        "    subprocess.run(cmd, shell=True)\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "agent implementation"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    agent_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    patch_text = subprocess.run(
        ["git", "diff", orig_sha, agent_sha],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    subprocess.run(
        ["git", "checkout", orig_sha],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    return orig_sha, agent_sha, patch_text


def test_security_and_quality_attribution_end_to_end(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    orig_sha, agent_sha, patch_text = _init_repo_with_agent_commit(repo_dir)

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="py-sec",
        url="https://github.com/sample/py-sec",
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
        report_json={"summary": {"primary_language": "Python"}},
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-SEC",
        title="Add command runner",
        description="Add command runner endpoint.",
        starting_commit_hash=orig_sha,
        functional_requirements=["Req 1"],
        acceptance_criteria=["AC 1 is testable"],
        edge_cases=["Edge 1"],
        technical_constraints=["Constraint 1"],
        relevant_files=["app.py"],
        unchanged_functionality=["legacy.py unchanged"],
        expected_behavior="Runs safely.",
        estimated_complexity="medium",
        status="approved",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    run = AgentEvaluationRun(
        task_id=task.id,
        repository_id=repo.id,
        provider="gemini",
        model_name="gemini-2.5-flash",
        starting_commit_hash=orig_sha,
        agent_commit_hash=agent_sha,
        agent_patch=patch_text,
        modified_files=["app.py", "requirements.txt"],
        status="ready_for_evaluation",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    run_id = run.id
    db.close()

    client = TestClient(app)
    resp = client.post(f"/api/agent-runs/{run_id}/security-report")
    assert resp.status_code == 201
    data = resp.json()

    assert data["status"] == "completed"
    assert "bandit" in data["tools_used"]
    assert "ruff" in data["tools_used"]
    assert "repoguard-static" in data["tools_used"]

    # Added dependency detected
    added_pkgs = {d["package"] for d in data["added_dependencies"]}
    assert "requests" in added_pkgs

    # Auth change detected
    assert len(data["auth_changes"]) >= 1

    # Attribution: legacy.py is pre-existing, app.py findings are newly introduced
    assert data["pre_existing_count"] >= 1
    assert data["newly_introduced_count"] >= 1
    assert "does not prove" in data["disclaimer"].lower()

    # Retrieval endpoint works
    get_resp = client.get(f"/api/agent-runs/{run_id}/security-report")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == data["id"]
