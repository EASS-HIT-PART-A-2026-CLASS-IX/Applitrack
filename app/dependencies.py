from typing import Annotated

from fastapi import Depends

from .database import SessionDep
from .repository_db import ApplicationRepository


def get_repository(session: SessionDep) -> ApplicationRepository:
    """Provide a database-backed ApplicationRepository to endpoints."""
    return ApplicationRepository(session)


RepositoryDep = Annotated[ApplicationRepository, Depends(get_repository)]
