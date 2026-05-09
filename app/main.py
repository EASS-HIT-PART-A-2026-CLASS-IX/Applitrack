from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .database import SettingsDep, init_db
from .dependencies import RepositoryDep
from .models import ApplicationCreate, ApplicationRead, ApplicationUpdate
from .security import require_role

logger = logging.getLogger("job-tracker")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Run database initialisation on startup (idempotent — safe to call every start)."""
    init_db()
    yield


app = FastAPI(
    title="Job Application Tracker",
    version="0.3.0",
    description=(
        "Track every stage of your job search — from first application to offer letter. "
        "Backed by SQLite via SQLModel. "
        "EX3: adds JWT auth, async refresh worker, and weekly digest."
    ),
    lifespan=lifespan,
)

# Allow the Streamlit dashboard (port 8501) to call this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://127.0.0.1:8501"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount auth router (POST /token)
app.include_router(auth_router)


# ---------------------------------------------------------------------------
# Diagnostics
# ---------------------------------------------------------------------------

@app.get("/health", tags=["diagnostics"])
def health(settings: SettingsDep) -> dict[str, str]:
    """Health check — returns service status and configured app name."""
    return {"status": "ok", "app": settings.app_name}


# ---------------------------------------------------------------------------
# Applications – CRUD (unchanged from EX1/EX2)
# ---------------------------------------------------------------------------

@app.get("/applications", response_model=list[ApplicationRead], tags=["applications"])
def list_applications(
    repository: RepositoryDep,
    skip: int = 0,
    limit: int = 100,
) -> list[ApplicationRead]:
    """List all job applications with optional pagination."""
    return repository.list(skip=skip, limit=limit)


@app.post(
    "/applications",
    response_model=ApplicationRead,
    status_code=status.HTTP_201_CREATED,
    tags=["applications"],
)
def create_application(
    payload: ApplicationCreate,
    repository: RepositoryDep,
) -> ApplicationRead:
    """Record a new job application."""
    application = repository.create(payload)
    logger.info(
        "application.created id=%s company=%s position=%s",
        application.id,
        application.company,
        application.position,
    )
    return application


@app.get(
    "/applications/{application_id}",
    response_model=ApplicationRead,
    tags=["applications"],
)
def read_application(application_id: int, repository: RepositoryDep) -> ApplicationRead:
    """Retrieve a specific application by ID."""
    application = repository.get(application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with id {application_id} not found",
        )
    return application


@app.patch(
    "/applications/{application_id}",
    response_model=ApplicationRead,
    tags=["applications"],
)
def update_application(
    application_id: int,
    payload: ApplicationUpdate,
    repository: RepositoryDep,
) -> ApplicationRead:
    """Partially update an application (e.g. advance status, add notes)."""
    application = repository.update(application_id, payload)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with id {application_id} not found",
        )
    logger.info(
        "application.updated id=%s status=%s",
        application.id,
        application.status,
    )
    return application


@app.delete(
    "/applications/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["applications"],
)
def delete_application(application_id: int, repository: RepositoryDep) -> None:
    """Delete an application by ID."""
    deleted = repository.delete(application_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with id {application_id} not found",
        )
    logger.info("application.deleted id=%s", application_id)


# ---------------------------------------------------------------------------
# EX3 – Async refresh endpoint (Session 09)
# Called by scripts/refresh.py worker; supports Idempotency-Key header.
# ---------------------------------------------------------------------------

@app.post(
    "/applications/{application_id}/refresh",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["worker"],
)
def refresh_application(
    application_id: int,
    repository: RepositoryDep,
    request: Request,
) -> dict:
    """Worker endpoint: acknowledge a stale-check ping for an application.

    Returns 202 Accepted so the async refresher can confirm the call landed.
    Returns 404 if the application does not exist.
    """
    application = repository.get(application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application with id {application_id} not found",
        )
    idem_key = request.headers.get("Idempotency-Key", "")
    trace_id = request.headers.get("X-Trace-Id", "")
    logger.info(
        "refresh.accepted app=%d idem=%s trace=%s",
        application_id,
        idem_key,
        trace_id,
    )
    return {
        "status": "accepted",
        "application_id": application_id,
        "task_id": idem_key or f"refresh-{application_id}",
    }


# ---------------------------------------------------------------------------
# EX3 – Admin stats endpoint (Session 11 – JWT-protected, role: admin)
# ---------------------------------------------------------------------------

@app.get("/admin/stats", tags=["admin"])
def admin_stats(
    repository: RepositoryDep,
    _claims: dict = Depends(require_role("admin")),
) -> dict:
    """Return aggregate application statistics.

    Requires a valid JWT with the 'admin' role.
    Obtain a token via POST /token with username=admin, password=secret.
    """
    apps = repository.list(limit=10_000)
    by_status: dict[str, int] = {}
    for a in apps:
        key = a.status.value
        by_status[key] = by_status.get(key, 0) + 1
    return {"total": len(apps), "by_status": by_status}
