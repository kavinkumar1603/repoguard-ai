-- PostgreSQL schema reference for RepoGuard AI

CREATE TABLE IF NOT EXISTS repositories (
    id SERIAL PRIMARY KEY,
    owner VARCHAR(100) NOT NULL,
    name VARCHAR(100) NOT NULL,
    url VARCHAR(500) NOT NULL UNIQUE,
    branch VARCHAR(255),
    original_commit_hash VARCHAR(40),
    latest_commit_hash VARCHAR(40),
    local_path VARCHAR(1000),
    clone_status VARCHAR(32) NOT NULL DEFAULT 'pending',
    analysis_status VARCHAR(32) NOT NULL DEFAULT 'not_started',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_repositories_url ON repositories (url);

CREATE TABLE IF NOT EXISTS repository_analyses (
    id SERIAL PRIMARY KEY,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    analyzed_commit_hash VARCHAR(40),
    report_json JSONB,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_repository_analyses_repository_id ON repository_analyses (repository_id);

CREATE TABLE IF NOT EXISTS feature_tasks (
    id SERIAL PRIMARY KEY,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    analysis_id INTEGER NOT NULL REFERENCES repository_analyses(id) ON DELETE CASCADE,
    task_id VARCHAR(64) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    starting_commit_hash VARCHAR(40) NOT NULL,
    functional_requirements JSONB NOT NULL,
    acceptance_criteria JSONB NOT NULL,
    edge_cases JSONB NOT NULL,
    technical_constraints JSONB NOT NULL,
    relevant_files JSONB NOT NULL,
    unchanged_functionality JSONB NOT NULL,
    expected_behavior TEXT NOT NULL,
    estimated_complexity VARCHAR(16) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending_review',
    model_name VARCHAR(100),
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_feature_tasks_repository_id ON feature_tasks (repository_id);
CREATE INDEX IF NOT EXISTS ix_feature_tasks_task_id ON feature_tasks (task_id);

CREATE TABLE IF NOT EXISTS reference_implementations (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    starting_commit_hash VARCHAR(40) NOT NULL,
    reference_commit_hash VARCHAR(40),
    patch_content TEXT,
    implementation_summary TEXT,
    changed_files JSONB NOT NULL DEFAULT '[]'::jsonb,
    original_tests_passed BOOLEAN NOT NULL DEFAULT FALSE,
    test_output TEXT,
    validation_passed BOOLEAN NOT NULL DEFAULT FALSE,
    validation_details JSONB,
    status VARCHAR(32) NOT NULL DEFAULT 'pending_review',
    error_message TEXT,
    model_name VARCHAR(100),
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_reference_implementations_task_id ON reference_implementations (task_id);
CREATE INDEX IF NOT EXISTS ix_reference_implementations_repository_id ON reference_implementations (repository_id);

CREATE TABLE IF NOT EXISTS test_suites (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    starting_commit_hash VARCHAR(40) NOT NULL,
    reference_commit_hash VARCHAR(40) NOT NULL,
    framework VARCHAR(50) NOT NULL,
    functional_test_file VARCHAR(500) NOT NULL,
    functional_test_code TEXT NOT NULL,
    functional_test_cases JSONB NOT NULL DEFAULT '[]'::jsonb,
    regression_test_file VARCHAR(500) NOT NULL,
    regression_test_code TEXT NOT NULL,
    regression_test_cases JSONB NOT NULL DEFAULT '[]'::jsonb,
    reference_functional_passed BOOLEAN NOT NULL DEFAULT FALSE,
    reference_regression_passed BOOLEAN NOT NULL DEFAULT FALSE,
    original_functional_failed BOOLEAN NOT NULL DEFAULT FALSE,
    original_regression_passed BOOLEAN NOT NULL DEFAULT FALSE,
    mutations_total INTEGER NOT NULL DEFAULT 0,
    mutations_killed INTEGER NOT NULL DEFAULT 0,
    mutation_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    mutation_results JSONB NOT NULL DEFAULT '[]'::jsonb,
    execution_logs JSONB,
    validation_passed BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(32) NOT NULL DEFAULT 'pending_review',
    error_message TEXT,
    model_name VARCHAR(100),
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_test_suites_task_id ON test_suites (task_id);
CREATE INDEX IF NOT EXISTS ix_test_suites_repository_id ON test_suites (repository_id);

CREATE TABLE IF NOT EXISTS agent_evaluation_runs (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    provider VARCHAR(64) NOT NULL,
    model_name VARCHAR(100) NOT NULL,
    starting_commit_hash VARCHAR(40) NOT NULL,
    agent_commit_hash VARCHAR(40),
    agent_summary TEXT,
    agent_patch TEXT,
    modified_files JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    error_message TEXT,
    execution_time_ms INTEGER,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    agent_config JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_agent_evaluation_runs_task_id ON agent_evaluation_runs (task_id);
CREATE INDEX IF NOT EXISTS ix_agent_evaluation_runs_repository_id ON agent_evaluation_runs (repository_id);

CREATE TABLE IF NOT EXISTS execution_reports (
    id SERIAL PRIMARY KEY,
    agent_run_id INTEGER NOT NULL REFERENCES agent_evaluation_runs(id) ON DELETE CASCADE,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    test_suite_id INTEGER NOT NULL REFERENCES test_suites(id) ON DELETE CASCADE,
    docker_image VARCHAR(200) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    original_tests_passed BOOLEAN NOT NULL DEFAULT FALSE,
    functional_tests_passed BOOLEAN NOT NULL DEFAULT FALSE,
    regression_tests_passed BOOLEAN NOT NULL DEFAULT FALSE,
    passed_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    stdout TEXT,
    stderr TEXT,
    suite_details JSONB,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_execution_reports_agent_run_id ON execution_reports (agent_run_id);

CREATE TABLE IF NOT EXISTS security_quality_reports (
    id SERIAL PRIMARY KEY,
    agent_run_id INTEGER NOT NULL REFERENCES agent_evaluation_runs(id) ON DELETE CASCADE,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    starting_commit_hash VARCHAR(40) NOT NULL,
    agent_commit_hash VARCHAR(40) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'completed',
    tools_used JSONB NOT NULL DEFAULT '[]'::jsonb,
    modified_files JSONB NOT NULL DEFAULT '[]'::jsonb,
    added_dependencies JSONB NOT NULL DEFAULT '[]'::jsonb,
    removed_dependencies JSONB NOT NULL DEFAULT '[]'::jsonb,
    auth_changes JSONB NOT NULL DEFAULT '[]'::jsonb,
    findings JSONB NOT NULL DEFAULT '[]'::jsonb,
    newly_introduced_count INTEGER NOT NULL DEFAULT 0,
    pre_existing_count INTEGER NOT NULL DEFAULT 0,
    inconclusive_count INTEGER NOT NULL DEFAULT 0,
    disclaimer TEXT NOT NULL,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_security_quality_reports_agent_run_id ON security_quality_reports (agent_run_id);

CREATE TABLE IF NOT EXISTS evaluation_scores (
    id SERIAL PRIMARY KEY,
    agent_run_id INTEGER NOT NULL REFERENCES agent_evaluation_runs(id) ON DELETE CASCADE,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    execution_report_id INTEGER NOT NULL REFERENCES execution_reports(id) ON DELETE CASCADE,
    security_report_id INTEGER NOT NULL REFERENCES security_quality_reports(id) ON DELETE CASCADE,
    feature_correctness_score DOUBLE PRECISION NOT NULL,
    regression_safety_score DOUBLE PRECISION NOT NULL,
    security_score DOUBLE PRECISION NOT NULL,
    architecture_consistency_score DOUBLE PRECISION NOT NULL,
    code_change_efficiency_score DOUBLE PRECISION NOT NULL,
    total_score DOUBLE PRECISION NOT NULL,
    critical_security_failure BOOLEAN NOT NULL DEFAULT FALSE,
    critical_regression_failure BOOLEAN NOT NULL DEFAULT FALSE,
    weights_used JSONB NOT NULL,
    explanations JSONB NOT NULL,
    scoring_evidence JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_evaluation_scores_agent_run_id ON evaluation_scores (agent_run_id);

CREATE TABLE IF NOT EXISTS benchmark_packages (
    id SERIAL PRIMARY KEY,
    task_id INTEGER NOT NULL REFERENCES feature_tasks(id) ON DELETE CASCADE,
    repository_id INTEGER NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    reference_implementation_id INTEGER NOT NULL REFERENCES reference_implementations(id) ON DELETE CASCADE,
    test_suite_id INTEGER NOT NULL REFERENCES test_suites(id) ON DELETE CASCADE,
    package_code VARCHAR(100) NOT NULL UNIQUE,
    archive_path VARCHAR(1000) NOT NULL,
    archive_sha256 VARCHAR(64) NOT NULL,
    package_manifest JSONB NOT NULL,
    validation_passed BOOLEAN NOT NULL DEFAULT FALSE,
    independent_execution_verified BOOLEAN NOT NULL DEFAULT FALSE,
    validation_report JSONB NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'ready',
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_benchmark_packages_task_id ON benchmark_packages (task_id);
