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
from app.schemas.task import AIUsageSummary  # noqa: E402
from app.schemas.test_suite import (  # noqa: E402
    GeneratedTestCaseSpec,
    GeneratedTestSuiteOutput,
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


def _init_repo_with_reference_commit(repo_dir: Path) -> tuple[str, str]:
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

    # Create a separate branch/commit for reference implementation and reset main back to orig_sha
    subprocess.run(
        ["git", "checkout", "-b", "ref-impl"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    (repo_dir / "app.py").write_text(
        "def greet(name: str) -> str:\n"
        "    return f'Hello, {name}'\n\n"
        "def is_valid_name(name: str) -> bool:\n"
        "    if not name or not name.strip():\n"
        "        return False\n"
        "    return True\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "reference implementation"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    ref_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()

    subprocess.run(
        ["git", "checkout", orig_sha],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    return orig_sha, ref_sha


def test_automated_test_generation_dual_worktree_and_mutation(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    orig_sha, ref_sha = _init_repo_with_reference_commit(repo_dir)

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
            "tests": {
                "test_files": ["test_app.py"],
                "test_frameworks": ["Pytest"],
                "test_commands": ["pytest"],
            },
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-TEST",
        title="Add is_valid_name helper",
        description="Validate non-empty names in app.py.",
        starting_commit_hash=orig_sha,
        functional_requirements=["is_valid_name(name) returns True for non-blank strings and False otherwise."],
        acceptance_criteria=["is_valid_name('Alice') is True and is_valid_name('   ') is False."],
        edge_cases=["Empty string and whitespace-only string return False."],
        technical_constraints=["Preserve greet() behavior."],
        relevant_files=["app.py"],
        unchanged_functionality=["greet() returns 'Hello, <name>'."],
        expected_behavior="app.py exports is_valid_name.",
        estimated_complexity="low",
        status="approved",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task_id = task.id

    client = TestClient(app)

    # 1. Fails if no validated reference implementation exists
    no_ref_resp = client.post(f"/api/tasks/{task_id}/test-suite")
    assert no_ref_resp.status_code == 400

    # 2. Add validated reference implementation
    ref = ReferenceImplementation(
        task_id=task.id,
        repository_id=repo.id,
        starting_commit_hash=orig_sha,
        reference_commit_hash=ref_sha,
        changed_files=["app.py"],
        original_tests_passed=True,
        validation_passed=True,
        status="approved",
    )
    db.add(ref)
    db.commit()
    db.close()

    # 3. Generate valid functional & regression test suite
    good_output = GeneratedTestSuiteOutput(
        framework="pytest",
        functional_test_file="tests/test_is_valid_name_functional.py",
        functional_test_code=(
            "from app import is_valid_name\n\n"
            "def test_valid_name():\n"
            "    assert is_valid_name('Alice') is True\n\n"
            "def test_blank_and_empty_name():\n"
            "    assert is_valid_name('') is False\n"
            "    assert is_valid_name('   ') is False\n"
        ),
        functional_test_cases=[
            GeneratedTestCaseSpec(
                name="test_valid_name",
                category="normal",
                description="Verifies non-empty name returns True.",
            ),
            GeneratedTestCaseSpec(
                name="test_blank_and_empty_name",
                category="edge_case",
                description="Verifies empty and whitespace strings return False.",
            ),
        ],
        regression_test_file="tests/test_greet_regression.py",
        regression_test_code=(
            "from app import greet\n\n"
            "def test_greet_existing_behavior():\n"
            "    assert greet('RepoGuard') == 'Hello, RepoGuard'\n"
        ),
        regression_test_cases=[
            GeneratedTestCaseSpec(
                name="test_greet_existing_behavior",
                category="existing_behavior",
                description="Verifies existing greet function remains unchanged.",
            )
        ],
    )
    fake_usage = AIUsageSummary(
        model_name="gemini-2.5-flash",
        prompt_tokens=140,
        completion_tokens=110,
        total_tokens=250,
    )

    with patch(
        "app.services.test_generation_service.GeminiService.generate_structured",
        return_value=(good_output, fake_usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        gen_resp = client.post(f"/api/tasks/{task_id}/test-suite")

    assert gen_resp.status_code == 201
    suite = gen_resp.json()
    assert suite["reference_functional_passed"] is True
    assert suite["reference_regression_passed"] is True
    assert suite["original_functional_failed"] is True
    assert suite["original_regression_passed"] is True
    assert suite["mutations_total"] >= 1
    assert suite["mutations_killed"] >= 1
    assert suite["mutation_score"] > 0
    assert suite["validation_passed"] is True
    assert suite["status"] == "pending_review"

    # 4. Approve validated test suite
    approve_resp = client.patch(
        f"/api/test-suites/{suite['id']}/review",
        json={"status": "approved"},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # 5. Reject overwriting an existing test file (test_app.py)
    overwrite_output = good_output.model_copy(
        update={"regression_test_file": "test_app.py"}
    )
    with patch(
        "app.services.test_generation_service.GeminiService.generate_structured",
        return_value=(overwrite_output, fake_usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        bad_resp = client.post(f"/api/tasks/{task_id}/test-suite")

    assert bad_resp.status_code == 201
    bad_suite = bad_resp.json()
    assert bad_suite["validation_passed"] is False
    assert bad_suite["status"] == "failed"
    assert (
        client.patch(
            f"/api/test-suites/{bad_suite['id']}/review",
            json={"status": "approved"},
        ).status_code
        == 400
    )
