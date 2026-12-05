import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import init_db
from app.routers import (
    agent_evaluations_router,
    analysis_router,
    dashboard_router,
    executions_router,
    packages_router,
    reference_implementations_router,
    repositories_router,
    scores_router,
    security_router,
    tasks_router,
    test_suites_router,
)

load_dotenv()


def get_cors_origins() -> list[str]:
    """Parse allowed CORS origins from the CORS_ORIGINS environment variable."""
    raw_origins = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize application resources on startup."""
    init_db()
    yield


app = FastAPI(
    title=os.getenv("APP_NAME", "RepoGuard AI Backend"),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(repositories_router)
app.include_router(analysis_router)
app.include_router(tasks_router)
app.include_router(reference_implementations_router)
app.include_router(test_suites_router)
app.include_router(agent_evaluations_router)
app.include_router(executions_router)
app.include_router(security_router)
app.include_router(scores_router)
app.include_router(packages_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Basic health-check endpoint."""
    return {"status": "ok", "service": "repoguard-ai-backend"}
