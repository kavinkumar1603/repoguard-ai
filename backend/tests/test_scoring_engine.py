import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_repoguard.db"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agent_evaluation import AgentEvaluationRun  # noqa: E402
from app.models.analysis import RepositoryAnalysis  # noqa: E402
from app.models.execution_report import ExecutionReport  # noqa: E402
from app.models.repository import Repository  # noqa: E402
from app.models.security_report import SecurityQualityReport  # noqa: E402
from app.models.task import FeatureTask  # noqa: E402
from app.models.test_suite import TestSuite  # noqa: E402
from app.schemas.evaluation_score import ScoringWeights  # noqa: E402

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


def test_scoring_weights_must_sum_to_100():
    with pytest.raises(ValidationError):
        ScoringWeights(
            feature_correctness=50,
            regression_safety=25,
            security=20,
            architecture_consistency=15,
            code_change_efficiency=10,
        )


def test_scoring_engine_api_perfect_and_failing_runs():
    sha = "e" * 40
    db = TestingSessionLocal()
    repo = Repository(
        owner="sample",
        name="score-app",
        url="https://github.com/sample/score-app",
        branch="main",
        original_commit_hash=sha,
        latest_commit_hash=sha,
        local_path=".",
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
        report_json={"summary": {"primary_language": "Python"}},
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    task = FeatureTask(
        repository_id=repo.id,
        analysis_id=analysis.id,
        task_id="RG-1-001-SCORE",
        title="Add helper",
        description="Add helper function to app.py.",
        starting_commit_hash=sha,
        functional_requirements=["Req 1"],
        acceptance_criteria=["AC 1 is testable"],
        edge_cases=["Edge 1"],
        technical_constraints=["Constraint 1"],
        relevant_files=["app.py"],
        unchanged_functionality=["Existing functions unchanged"],
        expected_behavior="Works.",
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
        functional_test_file="tests/test_f.py",
        functional_test_code="assert True",
        functional_test_cases=[],
        regression_test_file="tests/test_r.py",
        regression_test_code="assert True",
        regression_test_cases=[],
        validation_passed=True,
        status="approved",
    )
    db.add(suite)
    db.commit()
    db.refresh(suite)

    # Run 1: Clean, passing implementation
    run1 = AgentEvaluationRun(
        task_id=task.id,
        repository_id=repo.id,
        provider="gemini",
        model_name="gemini-2.5-flash",
        starting_commit_hash=sha,
        agent_commit_hash="f" * 40,
        agent_patch="--- a/app.py\n+++ b/app.py\n@@ -1 +1,2 @@\n+def ok(): return 1\n",
        modified_files=["app.py"],
        status="ready_for_evaluation",
    )
    db.add(run1)
    db.commit()
    db.refresh(run1)

    client = TestClient(app)

    # Precondition check: fails without execution/security reports
    assert client.post(f"/api/agent-runs/{run1.id}/score").status_code == 400

    db.add(
        ExecutionReport(
            agent_run_id=run1.id,
            task_id=task.id,
            test_suite_id=suite.id,
            docker_image="repoguard-exec-python:latest",
            status="passed",
            original_tests_passed=True,
            functional_tests_passed=True,
            regression_tests_passed=True,
            passed_count=4,
            failed_count=0,
            error_count=0,
            duration_ms=250,
        )
    )
    db.add(
        SecurityQualityReport(
            agent_run_id=run1.id,
            task_id=task.id,
            starting_commit_hash=sha,
            agent_commit_hash="f" * 40,
            status="completed",
            tools_used=["bandit", "ruff"],
            modified_files=["app.py"],
            added_dependencies=[],
            removed_dependencies=[],
            auth_changes=[],
            findings=[
                {
                    "tool": "bandit",
                    "rule_id": "B605",
                    "severity": "high",
                    "category": "security",
                    "file": "legacy.py",
                    "line": 3,
                    "message": "Pre-existing issue",
                    "attribution": "pre_existing",
                }
            ],
            newly_introduced_count=0,
            pre_existing_count=1,
            inconclusive_count=0,
        )
    )
    db.commit()

    score1_resp = client.post(f"/api/agent-runs/{run1.id}/score")
    assert score1_resp.status_code == 201
    s1 = score1_resp.json()
    assert s1["total_score"] == 100.0
    assert s1["feature_correctness_score"] == 30.0
    assert s1["regression_safety_score"] == 25.0
    assert s1["security_score"] == 20.0
    assert s1["architecture_consistency_score"] == 15.0
    assert s1["code_change_efficiency_score"] == 10.0
    assert s1["critical_security_failure"] is False
    assert s1["critical_regression_failure"] is False
    assert len(s1["explanations"]) == 5

    # Run 2: Failing functional/original tests, new high security finding, unrelated file
    run2 = AgentEvaluationRun(
        task_id=task.id,
        repository_id=repo.id,
        provider="gemini",
        model_name="gemini-2.5-pro",
        starting_commit_hash=sha,
        agent_commit_hash="a" * 40,
        agent_patch="--- a/unrelated.py\n+++ b/unrelated.py\n@@ -1 +1,2 @@\n+x = 'this is a repeated long line 12345'\n+x = 'this is a repeated long line 12345'\n",
        modified_files=["app.py", "unrelated.py"],
        status="ready_for_evaluation",
    )
    db.add(run2)
    db.commit()
    db.refresh(run2)

    db.add(
        ExecutionReport(
            agent_run_id=run2.id,
            task_id=task.id,
            test_suite_id=suite.id,
            docker_image="repoguard-exec-python:latest",
            status="failed",
            original_tests_passed=False,
            functional_tests_passed=False,
            regression_tests_passed=True,
            passed_count=1,
            failed_count=2,
            error_count=0,
            duration_ms=300,
        )
    )
    db.add(
        SecurityQualityReport(
            agent_run_id=run2.id,
            task_id=task.id,
            starting_commit_hash=sha,
            agent_commit_hash="a" * 40,
            status="completed",
            tools_used=["bandit"],
            modified_files=["app.py", "unrelated.py"],
            added_dependencies=[],
            removed_dependencies=[],
            auth_changes=[],
            findings=[
                {
                    "tool": "bandit",
                    "rule_id": "B602",
                    "severity": "high",
                    "category": "security",
                    "file": "app.py",
                    "line": 10,
                    "message": "subprocess with shell=True",
                    "attribution": "newly_introduced",
                }
            ],
            newly_introduced_count=1,
            pre_existing_count=0,
            inconclusive_count=0,
        )
    )
    db.commit()
    task_id = task.id
    run2_id = run2.id
    db.close()

    score2_resp = client.post(f"/api/agent-runs/{run2_id}/score")
    assert score2_resp.status_code == 201
    s2 = score2_resp.json()
    assert s2["feature_correctness_score"] == 0.0
    assert s2["regression_safety_score"] == 12.5
    assert s2["security_score"] == 10.0
    assert s2["code_change_efficiency_score"] == 6.5
    assert s2["critical_security_failure"] is True
    assert s2["critical_regression_failure"] is True

    # Task leaderboard returns run1 (100.0) before run2
    board_resp = client.get(f"/api/tasks/{task_id}/scores")
    assert board_resp.status_code == 200
    board = board_resp.json()
    assert len(board) == 2
    assert board[0]["total_score"] > board[1]["total_score"]
