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
