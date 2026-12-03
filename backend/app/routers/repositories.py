from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.repository import RepositoryCreateRequest, RepositoryResponse
from app.services.git_service import (
    InvalidRepositoryURLError,
    RepositoryCloneError,
    RepositoryUnavailableError,
)
from app.services.repository_service import (
    DuplicateRepositoryError,
    create_repository,
    delete_repository,
    get_repository,
    list_repositories,
    perform_clone_task,
)

router = APIRouter(prefix="/api/repositories", tags=["Repositories"])


@router.post(
    "",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def connect_repository(
    payload: RepositoryCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> RepositoryResponse:
    """Validate a public GitHub URL, register it, and start cloning in the background."""
    try:
        repo = create_repository(db, payload.url)
    except InvalidRepositoryURLError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except DuplicateRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except RepositoryUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except RepositoryCloneError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    background_tasks.add_task(perform_clone_task, repo.id)
    return RepositoryResponse.model_validate(repo)


@router.get("", response_model=list[RepositoryResponse])
def get_repositories(db: Session = Depends(get_db)) -> list[RepositoryResponse]:
    """List all connected repositories."""
    repos = list_repositories(db)
    return [RepositoryResponse.model_validate(repo) for repo in repos]


@router.get("/{repo_id}", response_model=RepositoryResponse)
def get_repository_by_id(
    repo_id: int, db: Session = Depends(get_db)
) -> RepositoryResponse:
    """Fetch details and status for a single connected repository."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    return RepositoryResponse.model_validate(repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_repository(repo_id: int, db: Session = Depends(get_db)) -> Response:
    """Disconnect a repository and delete its local clone."""
    repo = get_repository(db, repo_id)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository not found.",
        )
    delete_repository(db, repo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
