import json
import os
import subprocess
import zipfile
from pathlib import Path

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
    monkeypatch.setenv("TASK_PACKAGES_DIR", str(tmp_path / "packages"))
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


def test_benchmark_package_export_validation_and_download(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    orig_sha = _init_git_repo(repo_dir)

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="pkg-app",
        url="https://github.com/sample/pkg-app",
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
            "summary": {
                "primary_language": "Python",
                "languages": {"Python": 1},
                "frameworks": ["FastAPI"],
            },
            "dependencies": {"package_managers": ["pip"], "manifests": []},
            "tests": {"test_commands": ["pytest"]},
        },
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-PKG",
        title="Add bye helper",
        description="Add bye(name) helper function to app.py.",
        starting_commit_hash=orig_sha,
        functional_requirements=["bye(name: str) -> str returns 'Bye, <name>'."],
        acceptance_criteria=["bye('Ada') returns 'Bye, Ada'."],
        edge_cases=["Empty string returns 'Bye, '."],
        technical_constraints=["Preserve greet()."],
        relevant_files=["app.py"],
        unchanged_functionality=["greet() returns 'Hello, <name>'."],
        expected_behavior="app.py exports both greet and bye.",
        estimated_complexity="low",
        status="approved",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task_id = task.id

    client = TestClient(app)

    # 1. Fails without approved reference implementation & test suite
    assert client.post(f"/api/tasks/{task_id}/package").status_code == 400

    valid_patch = (
        "--- a/app.py\n"
        "+++ b/app.py\n"
        "@@ -1,2 +1,6 @@\n"
        " def greet(name: str) -> str:\n"
        "     return f'Hello, {name}'\n"
        "+\n"
        "+\n"
        "+def bye(name: str) -> str:\n"
        "+    return f'Bye, {name}'\n"
    )
    db.add(
        ReferenceImplementation(
            task_id=task.id,
            repository_id=repo.id,
            starting_commit_hash=orig_sha,
            reference_commit_hash="b" * 40,
            patch_content=valid_patch,
            implementation_summary="Added bye() helper.",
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
            reference_commit_hash="b" * 40,
            framework="pytest",
            functional_test_file="tests/test_bye_functional.py",
            functional_test_code=(
                "from app import bye\n\ndef test_bye():\n    assert bye('Ada') == 'Bye, Ada'\n"
            ),
            functional_test_cases=[
                {"name": "test_bye", "category": "normal", "description": "Tests bye()."}
            ],
            regression_test_file="tests/test_greet_regression.py",
            regression_test_code=(
                "from app import greet\n\ndef test_greet():\n    assert greet('Ada') == 'Hello, Ada'\n"
            ),
            regression_test_cases=[
                {"name": "test_greet", "category": "regression", "description": "Tests greet()."}
            ],
            reference_functional_passed=True,
            reference_regression_passed=True,
            original_functional_failed=True,
            original_regression_passed=True,
            mutations_total=1,
            mutations_killed=1,
            mutation_score=1.0,
            mutation_results=[],
            validation_passed=True,
            status="approved",
        )
    )
    db.commit()
    db.close()

    # 2. Export and independently verify package
    exp_resp = client.post(f"/api/tasks/{task_id}/package")
    assert exp_resp.status_code == 201
    pkg = exp_resp.json()
    assert pkg["validation_passed"] is True
    assert pkg["independent_execution_verified"] is True
    assert pkg["status"] == "ready"

    archive_path = Path(pkg["archive_path"])
    assert archive_path.is_file()

    # 3. Inspect ZIP structure & exact task interface fields
    with zipfile.ZipFile(archive_path, "r") as zf:
        names = set(zf.namelist())
        assert "agent_visible/task.json" in names
        assert "agent_visible/repository.json" in names
        assert "agent_visible/README.md" in names
        assert "evaluation_hidden/reference/reference.patch" in names
        assert "evaluation_hidden/tests/functional/tests/test_bye_functional.py" in names
        assert "evaluation_hidden/tests/regression/tests/test_greet_regression.py" in names
        assert "evaluation_hidden/validation_evidence.json" in names
        assert "manifest.json" in names

        task_json = json.loads(zf.read("agent_visible/task.json"))
        expected_fields = {
            "task_id",
            "title",
            "description",
            "starting_commit_hash",
            "functional_requirements",
            "acceptance_criteria",
            "edge_cases",
            "technical_constraints",
            "relevant_files",
            "unchanged_functionality",
            "expected_behavior",
            "estimated_complexity",
        }
        assert set(task_json.keys()) == expected_fields
        assert task_json["starting_commit_hash"] == orig_sha

    # 4. Get & Download endpoints
    get_resp = client.get(f"/api/tasks/{task_id}/package")
    assert get_resp.status_code == 200

    dl_resp = client.get(f"/api/packages/{pkg['id']}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.headers["content-type"] == "application/zip"
    assert len(dl_resp.content) > 0
