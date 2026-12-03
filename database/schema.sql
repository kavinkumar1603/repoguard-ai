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
