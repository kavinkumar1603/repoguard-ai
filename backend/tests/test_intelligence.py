import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.repository import Repository  # noqa: E402
from app.services import analysis_service  # noqa: E402
from app.services.intelligence import analyze_repository  # noqa: E402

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


def _create_sample_react_node_repo(root: Path) -> Path:
    """Create a realistic sample React + Node.js (Express) repository on disk."""
    # Excluded directories & secret files that MUST be ignored
    (root / "node_modules" / "react").mkdir(parents=True)
    (root / "node_modules" / "react" / "index.js").write_text("module.exports = {};", encoding="utf-8")
    (root / ".git").mkdir(parents=True)
    (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (root / ".env").write_text("SECRET_KEY=supersecret", encoding="utf-8")
    (root / "dist").mkdir(parents=True)
    (root / "dist" / "bundle.js").write_text("console.log('built');", encoding="utf-8")

    # Root package.json (Node.js backend)
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "sample-react-node-app",
                "main": "server/index.js",
                "scripts": {
                    "dev": "node server/index.js",
                    "test": "jest",
                },
                "dependencies": {
                    "express": "^4.19.0",
                    "mongoose": "^8.0.0",
                },
                "devDependencies": {
                    "jest": "^29.7.0",
                },
            }
        ),
        encoding="utf-8",
    )

    # Backend files
    (root / "server" / "models").mkdir(parents=True)
    (root / "server" / "routes").mkdir(parents=True)
    (root / "server" / "index.js").write_text(
        "const express = require('express');\n"
        "const userRoutes = require('./routes/users');\n"
        "const app = express();\n"
        "app.get('/health', (req, res) => res.json({ ok: true }));\n"
        "module.exports = app;\n",
        encoding="utf-8",
    )
    (root / "server" / "routes" / "users.js").write_text(
        "const express = require('express');\n"
        "const router = express.Router();\n"
        "router.get('/api/users', async function listUsers(req, res) { res.json([]); });\n"
        "router.post('/api/users', (req, res) => res.status(201).json({}));\n"
        "module.exports = router;\n",
        encoding="utf-8",
    )
    (root / "server" / "models" / "User.js").write_text(
        "const mongoose = require('mongoose');\n"
        "const UserSchema = new mongoose.Schema({ email: String });\n"
        "module.exports = mongoose.model('User', UserSchema);\n",
        encoding="utf-8",
    )

    # Frontend (React + TypeScript + Vite)
    (root / "client" / "src" / "components").mkdir(parents=True)
    (root / "client" / "package.json").write_text(
        json.dumps(
            {
                "name": "client",
                "scripts": {"dev": "vite", "test:ui": "vitest run"},
                "dependencies": {
                    "react": "^19.0.0",
                    "react-dom": "^19.0.0",
                },
                "devDependencies": {
                    "vite": "^6.0.0",
                    "tailwindcss": "^4.0.0",
                    "vitest": "^2.0.0",
                },
            }
        ),
        encoding="utf-8",
    )
    (root / "client" / "src" / "main.tsx").write_text(
        "import React from 'react';\n"
        "import { App } from './App';\n",
        encoding="utf-8",
    )
    (root / "client" / "src" / "App.tsx").write_text(
        "import { Header } from './components/Header';\n"
        "export function App() {\n"
        "  return <Header />;\n"
        "}\n",
        encoding="utf-8",
    )
    (root / "client" / "src" / "components" / "Header.tsx").write_text(
        "export const Header = () => <header>RepoGuard</header>;\n",
        encoding="utf-8",
    )

    # Test files & unsupported file
    (root / "server" / "tests").mkdir(parents=True)
    (root / "server" / "tests" / "users.test.js").write_text(
        "test('works', () => expect(1).toBe(1));\n",
        encoding="utf-8",
    )
    (root / "README.customext").write_text("unsupported extension", encoding="utf-8")

    return root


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


def test_analyze_sample_react_node_repository(tmp_path: Path):
    repo_root = _create_sample_react_node_repo(tmp_path / "sample-repo")
    report = analyze_repository(repo_root)

    # Exclusions verified
    all_paths = {f["path"] for f in report["structure"]["files"]}
    assert not any("node_modules" in p for p in all_paths)
    assert not any(p.startswith(".git") for p in all_paths)
    assert ".env" not in all_paths
    assert not any(p.startswith("dist") for p in all_paths)

    # Languages & unsupported file handling
    assert "JavaScript" in report["summary"]["languages"]
    assert "TypeScript (TSX)" in report["summary"]["languages"]
    assert report["summary"]["unsupported_files_count"] == 1
    assert report["structure"]["unsupported_files"][0]["extension"] == ".customext"

    # Frameworks & dependencies
    frameworks = set(report["summary"]["frameworks"])
    assert {"Express", "Mongoose", "React", "Vite", "Tailwind CSS"}.issubset(frameworks)
    assert "npm" in report["dependencies"]["package_managers"]

    # Entry points
    entry_paths = {ep["path"] for ep in report["entry_points"]}
    assert "server/index.js" in entry_paths
    assert "client/src/main.tsx" in entry_paths

    # API endpoints
    endpoints = {(ep["method"], ep["path"]) for ep in report["api_endpoints"]}
    assert ("GET", "/health") in endpoints
    assert ("GET", "/api/users") in endpoints
    assert ("POST", "/api/users") in endpoints

    # Database models
    models = {(m["name"], m["kind"]) for m in report["database_models"]}
    assert ("User", "Mongoose Model") in models

    # Symbols & imports
    fn_names = {fn["name"] for fn in report["symbols"]["functions"]}
    assert {"listUsers", "App", "Header"}.issubset(fn_names)
    imports_by_file = {item["file"]: item["imports"] for item in report["imports"]}
    assert "express" in imports_by_file["server/index.js"]
    assert "./components/Header" in imports_by_file["client/src/App.tsx"]

    # Tests
    assert "server/tests/users.test.js" in report["tests"]["test_files"]
    assert "Jest" in report["tests"]["test_frameworks"]
    assert "Vitest" in report["tests"]["test_frameworks"]
    assert "npm run test" in report["tests"]["test_commands"]


def test_analysis_api_endpoints_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    repo_root = _create_sample_react_node_repo(tmp_path / "sample-repo")
    monkeypatch.setattr(analysis_service, "SessionLocal", TestingSessionLocal)

    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="react-node-app",
        url="https://github.com/sample/react-node-app",
        branch="main",
        original_commit_hash="b" * 40,
        latest_commit_hash="b" * 40,
        local_path=str(repo_root),
        clone_status="cloned",
        analysis_status="not_started",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    repo_id = repo.id
    db.close()

    client = TestClient(app)

    # Trigger analysis (BackgroundTasks executes synchronously inside TestClient)
    post_resp = client.post(f"/api/repositories/{repo_id}/analysis")
    assert post_resp.status_code == 202

    # Retrieve analysis results
    get_resp = client.get(f"/api/repositories/{repo_id}/analysis")
    assert get_resp.status_code == 200
    data = get_resp.json()
    assert data["status"] == "completed"
    assert data["analyzed_commit_hash"] == "b" * 40
    assert data["report_json"]["summary"]["primary_language"] in {
        "JavaScript",
        "TypeScript (TSX)",
    }
    assert len(data["report_json"]["api_endpoints"]) == 3
