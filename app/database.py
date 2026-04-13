from collections.abc import Generator
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from .config import Settings


def get_settings() -> Settings:
    """Dependency for accessing application settings."""
    return Settings()


SettingsDep = Annotated[Settings, Depends(get_settings)]

# Instantiate settings once at module load time
settings = get_settings()

# Ensure the data directory exists before SQLite tries to create the file
if "sqlite" in settings.database_url and ":memory:" not in settings.database_url:
    _db_path = settings.database_url.split("sqlite:///")[-1]
    Path(_db_path).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    settings.database_url,
    echo=False,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)


def init_db() -> None:
    """Create all tables from SQLModel metadata.

    Use this for quick local setup or in scripts.
    For production / CI workflows, prefer `alembic upgrade head` so that
    schema history is tracked and rollbacks are possible.
    """
    from . import models  # noqa: F401 — registers models with SQLModel.metadata

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a scoped database session."""
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
