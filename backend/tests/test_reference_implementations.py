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
from app.models.repository import Repository  # noqa: E402
from app.models.task import FeatureTask  # noqa: E402
from app.schemas.reference_implementation import GeneratedPatchOutput  # noqa: E402
from app.schemas.task import AIUsageSummary  # noqa: E402
from app.services.worktree_service import (  # noqa: E402
    InvalidPatchError,
    validate_patch_safety,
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


def _init_temp_git_repo(repo_dir: Path) -> str:
    repo_dir.mkdir(parents=True, exist_ok=True)
    (repo_dir / "app.py").write_text(
        "def greet(name: str) -> str:\n    return f'Hello, {name}'\n",
        encoding="utf-8",
    )
    (repo_dir / "test_app.py").write_text(
        "from app import greet\n\ndef test_greet():\n    assert greet('World') == 'Hello, World'\n",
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
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return sha


@pytest.mark.parametrize(
    "bad_patch",
    [
        "",
        "not a diff",
        "--- a/../secret.py\n+++ b/../secret.py\n@@ -1 +1 @@\n-a\n+b\n",
        "--- a/.env\n+++ b/.env\n@@ -1 +1 @@\n-a\n+b\n",
        "--- a/.git/config\n+++ b/.git/config\n@@ -1 +1 @@\n-a\n+b\n",
        "--- a/C:/temp/evil.py\n+++ b/C:/temp/evil.py\n@@ -1 +1 @@\n-a\n+b\n",
    ],
)
def test_validate_patch_safety_rejects_unsafe_diffs(bad_patch: str):
    with pytest.raises(InvalidPatchError):
        validate_patch_safety(bad_patch)


def test_reference_implementation_workflow_with_real_git_worktree(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    orig_sha = _init_temp_git_repo(repo_dir)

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
            "tests": {"test_commands": ["pytest"]},
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-TEST",
        title="Add farewell helper to app.py",
        description="Add a farewell(name) function returning Goodbye, <name>.",
        starting_commit_hash=orig_sha,
        functional_requirements=["Add farewell(name: str) -> str in app.py."],
        acceptance_criteria=["farewell('World') returns 'Goodbye, World'."],
        edge_cases=["Empty string input returns 'Goodbye, '."],
        technical_constraints=["Keep greet() unchanged."],
        relevant_files=["app.py"],
        unchanged_functionality=["greet() behavior must remain unchanged."],
        expected_behavior="app.py exports both greet and farewell.",
        estimated_complexity="low",
        status="pending_review",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task_id = task.id
    db.close()

    client = TestClient(app)

    # 1. Cannot generate reference implementation before task is approved
    unapproved_resp = client.post(f"/api/tasks/{task_id}/reference-implementation")
    assert unapproved_resp.status_code == 400

    # 2. Approve the task
    assert (
        client.patch(
            f"/api/tasks/{task_id}/review", json={"status": "approved"}
        ).status_code
        == 200
    )

    # 3. Generate valid reference patch using mocked Gemini
    valid_patch = (
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1,2 +1,6 @@\n"
        " def greet(name: str) -> str:\n"
        "     return f'Hello, {name}'\n"
        "+\n"
        "+\n"
        "+def farewell(name: str) -> str:\n"
        "+    return f'Goodbye, {name}'\n"
    )
    fake_output = GeneratedPatchOutput(
        summary="Added farewell(name) helper in app.py while keeping greet() intact.",
        patch=valid_patch,
        expected_changed_files=["app.py"],
    )
    fake_usage = AIUsageSummary(
        model_name="gemini-2.5-flash",
        prompt_tokens=100,
        completion_tokens=60,
        total_tokens=160,
    )

    with patch(
        "app.services.reference_service.GeminiService.generate_structured",
        return_value=(fake_output, fake_usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        gen_resp = client.post(f"/api/tasks/{task_id}/reference-implementation")

    assert gen_resp.status_code == 201
    ref = gen_resp.json()
    assert ref["starting_commit_hash"] == orig_sha
    assert ref["reference_commit_hash"] is not None
    assert ref["reference_commit_hash"] != orig_sha
    assert ref["changed_files"] == ["app.py"]
    assert ref["original_tests_passed"] is True
    assert ref["validation_passed"] is True
    assert ref["status"] == "pending_review"

    # 4. Verify original repository was NEVER modified
    current_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert current_head == orig_sha
    assert "farewell" not in (repo_dir / "app.py").read_text(encoding="utf-8")

    # 5. Approve validated reference implementation
    approve_resp = client.patch(
        f"/api/reference-implementations/{ref['id']}/review",
        json={"status": "approved"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # 6. Invalid patch cannot be approved
    bad_output = GeneratedPatchOutput(
        summary="Broken patch that does not apply cleanly.",
        patch="--- a/app.py\n+++ b/app.py\n@@ -99,1 +99,1 @@\n-missing\n+added\n",
        expected_changed_files=["app.py"],
    )
    with patch(
        "app.services.reference_service.GeminiService.generate_structured",
        return_value=(bad_output, fake_usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        fail_resp = client.post(f"/api/tasks/{task_id}/reference-implementation")

    assert fail_resp.status_code == 201
    failed_ref = fail_resp.json()
    assert failed_ref["status"] == "failed"
    assert failed_ref["validation_passed"] is False

    bad_approve = client.patch(
        f"/api/reference-implementations/{failed_ref['id']}/review",
        json={"status": "approved"},
    )
    assert bad_approve.status_code == 400
