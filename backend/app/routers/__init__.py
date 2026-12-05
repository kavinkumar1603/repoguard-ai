from app.routers.agent_evaluations import router as agent_evaluations_router
from app.routers.analysis import router as analysis_router
from app.routers.dashboard import router as dashboard_router
from app.routers.executions import router as executions_router
from app.routers.packages import router as packages_router
from app.routers.reference_implementations import (
    router as reference_implementations_router,
)
from app.routers.repositories import router as repositories_router
from app.routers.scores import router as scores_router
from app.routers.security import router as security_router
from app.routers.tasks import router as tasks_router
from app.routers.test_suites import router as test_suites_router

__all__ = [
    "agent_evaluations_router",
    "analysis_router",
    "dashboard_router",
    "executions_router",
    "packages_router",
    "reference_implementations_router",
    "repositories_router",
    "scores_router",
    "security_router",
    "tasks_router",
    "test_suites_router",
]
