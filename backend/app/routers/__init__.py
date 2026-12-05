from app.routers.analysis import router as analysis_router
from app.routers.repositories import router as repositories_router
from app.routers.tasks import router as tasks_router

__all__ = ["analysis_router", "repositories_router", "tasks_router"]
