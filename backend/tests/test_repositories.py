import os
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Point app database to an in-memory/file test SQLite DB before importing app.main
os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import repository_service  # noqa: E402
from app.services.git_service import (  # noqa: E402
    InvalidRepositoryURLError,
    RepositoryUnavailableError,
    build_repo_destination,
    parse_and_validate_github_url,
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
    monkeypatch.setenv("REPOS_WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setattr(repository_service, "SessionLocal", TestingSessionLocal)
    app.dependency_overrides[get_db] = override_get_db
    Base.metadata.create_all(bind=TEST_ENGINE)
    yield
    Base.metadata.drop_all(bind=TEST_ENGINE)
    app.dependency_overrides.clear()
    TEST_ENGINE.dispose()
    db_file = Path("test_repoguard.db")
    if db_file.exists():
        db_file.unlink()


@pytest.mark.parametrize(
    "raw_url,expected_owner,expected_name,expected_canonical",
    [
        (
            "https://github.com/octocat/Hello-World",
            "octocat",
            "Hello-World",
            "https://github.com/octocat/Hello-World",
        ),
        (
            "https://github.com/octocat/Hello-World.git",
            "octocat",
            "Hello-World",
            "https://github.com/octocat/Hello-World",
        ),
        (
            "  https://github.com/octocat/Hello-World/  ",
            "octocat",
            "Hello-World",
            "https://github.com/octocat/Hello-World",
        ),
    ],
)
def test_parse_valid_github_urls(
    raw_url: str, expected_owner: str, expected_name: str, expected_canonical: str
):
    parsed = parse_and_validate_github_url(raw_url)
    assert parsed.owner == expected_owner
    assert parsed.name == expected_name
    assert parsed.canonical_url == expected_canonical


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "   ",
        "http://github.com/octocat/Hello-World",
        "file:///C:/Windows/System32",
        "ssh://git@github.com/octocat/Hello-World.git",
        "https://gitlab.com/octocat/Hello-World",
        "https://user:pass@github.com/octocat/Hello-World",
        "https://github.com:443/octocat/Hello-World",
        "https://github.com/octocat/Hello-World?tab=readme",
        "https://github.com/octocat/Hello-World#readme",
        "https://github.com/octocat",
        "https://github.com/octocat/Hello-World/tree/main",
        "https://github.com/../Hello-World",
        "https://github.com/octocat/..%2fsecret",
        "https://github.com/octocat/Hello World",
    ],
)
def test_parse_rejects_invalid_or_unsafe_urls(invalid_url: str):
    with pytest.raises(InvalidRepositoryURLError):
        parse_and_validate_github_url(invalid_url)


def test_build_repo_destination_stays_inside_workspace(tmp_path: Path):
    dest = build_repo_destination("octocat", "Hello-World", workspace_root=tmp_path)
    assert dest.parent == tmp_path.resolve()
    assert dest.name == "octocat__Hello-World"


def test_repository_api_lifecycle():
    client = TestClient(app)

    # 1. Invalid URL rejected
    resp = client.post("/api/repositories", json={"url": "http://github.com/a/b"})
    assert resp.status_code == 422

    # 2. Unavailable repo rejected
    with patch(
        "app.services.repository_service.verify_public_github_repo",
        side_effect=RepositoryUnavailableError("Repository is unavailable."),
    ):
        resp = client.post(
            "/api/repositories",
            json={"url": "https://github.com/octocat/does-not-exist-xyz"},
        )
        assert resp.status_code == 400
        assert "unavailable" in resp.json()["detail"].lower()

    # 3. Connect valid repo and run clone background task
    fake_sha = "a" * 40
    with (
        patch("app.services.repository_service.verify_public_github_repo"),
        patch(
            "app.services.repository_service.clone_repository",
            return_value=("main", fake_sha),
        ),
    ):
        resp = client.post(
            "/api/repositories",
            json={"url": "https://github.com/octocat/Hello-World.git"},
        )
        assert resp.status_code == 201
        created = resp.json()
        assert created["owner"] == "octocat"
        assert created["name"] == "Hello-World"
        assert created["url"] == "https://github.com/octocat/Hello-World"

    # 4. Verify background task updated metadata
    detail_resp = client.get(f"/api/repositories/{created['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["clone_status"] == "cloned"
    assert detail["analysis_status"] == "not_started"
    assert detail["branch"] == "main"
    assert detail["original_commit_hash"] == fake_sha
    assert detail["latest_commit_hash"] == fake_sha

    # 5. Duplicate repo rejected (different casing + trailing slash)
    dup_resp = client.post(
        "/api/repositories",
        json={"url": "https://github.com/OCTOCAT/hello-world/"},
    )
    assert dup_resp.status_code == 409

    # 6. List repositories
    list_resp = client.get("/api/repositories")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # 7. Delete repository
    del_resp = client.delete(f"/api/repositories/{created['id']}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/repositories/{created['id']}").status_code == 404
