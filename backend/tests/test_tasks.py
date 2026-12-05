import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.analysis import RepositoryAnalysis  # noqa: E402
from app.models.repository import Repository  # noqa: E402
from app.schemas.task import (  # noqa: E402
    AIUsageSummary,
    GeneratedTaskBatch,
    GeneratedTaskCandidate,
)
from app.services.ai.gemini_service import (  # noqa: E402
    GeminiConfigurationError,
    GeminiService,
)
from app.services.ai.task_validator import validate_generated_tasks  # noqa: E402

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
def setup_test_db():
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)
    app.dependency_overrides.clear()
    TEST_ENGINE.dispose()
    db_file = Path("test_repoguard.db")
    if db_file.exists():
        db_file.unlink()


def _valid_candidate(**overrides) -> GeneratedTaskCandidate:
    base = {
        "title": "Add pagination to GET /api/users endpoint",
        "description": "Support limit and offset query parameters on the users listing endpoint so large datasets paginate cleanly.",
        "functional_requirements": [
            "Accept optional limit (default 20, max 100) and offset (default 0) query parameters on GET /api/users."
        ],
        "acceptance_criteria": [
            "GET /api/users?limit=5&offset=10 returns at most 5 user items starting at offset 10.",
            "GET /api/users?limit=-1 returns HTTP 400 with a validation error message.",
        ],
        "edge_cases": [
            "Negative limit or offset values must be rejected with HTTP 400.",
            "Offset beyond total user count returns an empty list with HTTP 200.",
        ],
        "technical_constraints": [
            "Use existing Express router patterns in server/routes/users.js.",
            "Do not change the response item schema for individual users.",
        ],
        "relevant_files": ["server/routes/users.js"],
        "unchanged_functionality": [
            "Existing POST /api/users creation behavior and GET /health endpoint remain unchanged."
        ],
        "expected_behavior": "The users endpoint returns paginated slices while preserving default behavior when no query params are supplied.",
        "estimated_complexity": "low",
    }
    base.update(overrides)
    return GeneratedTaskCandidate(**base)


def test_rejects_vague_placeholder_task():
    with pytest.raises(ValidationError):
        _valid_candidate(title="TBD implement something")


def test_task_validator_filters_hallucinated_files_and_existing_endpoints(
    tmp_path: Path,
):
    (tmp_path / "server" / "routes").mkdir(parents=True)
    (tmp_path / "server" / "routes" / "users.js").write_text("// users", encoding="utf-8")

    analysis_report = {
        "structure": {"files": [{"path": "server/routes/users.js"}]},
        "api_endpoints": [{"method": "GET", "path": "/health"}],
    }

    hallucinated_file_task = _valid_candidate(
        title="Add caching to nonexistent file",
        relevant_files=["src/does/not/exist.ts"],
    )
    existing_endpoint_task = _valid_candidate(
        title="Add GET /health endpoint for monitoring",
        description="Implement GET /health to return service status JSON.",
    )
    good_task = _valid_candidate()

    valid, rejected = validate_generated_tasks(
        [hallucinated_file_task, existing_endpoint_task, good_task],
        analysis_report=analysis_report,
        repo_root=tmp_path,
        existing_titles=[],
    )

    assert len(valid) == 1
    assert valid[0].title == good_task.title
    assert len(rejected) == 2


def test_gemini_service_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(GeminiConfigurationError):
        GeminiService()


def test_gemini_service_parses_structured_output_and_usage(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-123")
    candidate = _valid_candidate()
    fake_json = json.dumps({"tasks": [candidate.model_dump()]})
    fake_response = SimpleNamespace(
        text=fake_json,
        usage_metadata=SimpleNamespace(
            prompt_token_count=120,
            candidates_token_count=85,
            total_token_count=205,
        ),
    )

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = fake_response

    with patch("app.services.ai.gemini_service.genai.Client", return_value=mock_client):
        service = GeminiService()
        parsed, usage = service.generate_structured(
            prompt="test prompt",
            system_instruction="test system",
            response_schema=GeneratedTaskBatch,
        )

    assert len(parsed.tasks) == 1
    assert parsed.tasks[0].title == candidate.title
    assert usage.prompt_tokens == 120
    assert usage.completion_tokens == 85
    assert usage.total_tokens == 205


def test_task_generation_and_review_api_workflow(tmp_path: Path):
    (tmp_path / "server" / "routes").mkdir(parents=True)
    (tmp_path / "server" / "routes" / "users.js").write_text("// users", encoding="utf-8")

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="api-app",
        url="https://github.com/sample/api-app",
        branch="main",
        original_commit_hash="c" * 40,
        latest_commit_hash="c" * 40,
        local_path=str(tmp_path),
        clone_status="cloned",
        analysis_status="completed",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)

    client = TestClient(app)

    # 1. Fails if analysis does not exist yet
    resp_no_analysis = client.post(f"/api/repositories/{repo.id}/tasks/generate")
    assert resp_no_analysis.status_code == 400

    # 2. Insert completed analysis
    analysis = RepositoryAnalysis(
        repository_id=repo.id,
        status="completed",
        analyzed_commit_hash="c" * 40,
        report_json={
            "summary": {"primary_language": "JavaScript", "frameworks": ["Express"]},
            "structure": {"files": [{"path": "server/routes/users.js"}]},
            "dependencies": {"package_managers": ["npm"]},
            "entry_points": [],
            "api_endpoints": [{"method": "GET", "path": "/health"}],
            "database_models": [],
            "symbols": {"classes": [], "functions": []},
            "tests": {"test_files": [], "test_frameworks": [], "test_commands": []},
        },
    )
    db.add(analysis)
    db.commit()
    repo_id = repo.id
    db.close()

    # 3. Generate tasks with mocked GeminiService
    valid_task = _valid_candidate()
    invalid_task = _valid_candidate(
        title="Modify missing file",
        relevant_files=["nonexistent/file.js"],
    )
    fake_batch = GeneratedTaskBatch(tasks=[valid_task, invalid_task])
    fake_usage = AIUsageSummary(
        model_name="gemini-2.5-flash",
        prompt_tokens=150,
        completion_tokens=90,
        total_tokens=240,
    )

    with patch(
        "app.services.task_service.GeminiService.generate_structured",
        return_value=(fake_batch, fake_usage),
    ), patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
        gen_resp = client.post(
            f"/api/repositories/{repo_id}/tasks/generate",
            json={"max_tasks": 2, "focus_area": "pagination"},
        )

    assert gen_resp.status_code == 201
    gen_data = gen_resp.json()
    assert len(gen_data["tasks"]) == 1
    assert gen_data["rejected_count"] == 1
    assert gen_data["usage"]["total_tokens"] == 240
    created_task = gen_data["tasks"][0]
    assert created_task["starting_commit_hash"] == "c" * 40
    assert created_task["status"] == "pending_review"

    # 4. List tasks
    list_resp = client.get(f"/api/repositories/{repo_id}/tasks")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # 5. Approve task
    review_resp = client.patch(
        f"/api/tasks/{created_task['id']}/review",
        json={"status": "approved"},
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["status"] == "approved"
