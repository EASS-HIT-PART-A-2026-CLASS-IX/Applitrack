"""Typed HTTP client for the Job Application Tracker API.

All dashboard and CLI code imports from here — keeping the API base URL and
trace headers in one place means only this file needs changing if the server
address or auth scheme ever changes.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict


class UISettings(BaseSettings):
    api_base_url: str = "http://localhost:8000"
    trace_id: str = "ui-streamlit"

    model_config = SettingsConfigDict(
        env_prefix="JOB_TRACKER_",
        env_file=".env",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def _settings() -> UISettings:
    return UISettings()


@lru_cache(maxsize=1)
def _client() -> httpx.Client:
    s = _settings()
    return httpx.Client(
        base_url=s.api_base_url,
        headers={"X-Trace-Id": s.trace_id},
        timeout=5.0,
    )


# ---------------------------------------------------------------------------
# Public API — one function per HTTP operation
# ---------------------------------------------------------------------------

def list_applications(*, status: str | None = None) -> list[dict[str, Any]]:
    """Return all applications, optionally filtered by status."""
    params = {"status": status} if status else None
    response = _client().get("/applications", params=params)
    response.raise_for_status()
    return response.json()


def get_application(application_id: int) -> dict[str, Any]:
    """Return a single application by ID (raises HTTPStatusError if not found)."""
    response = _client().get(f"/applications/{application_id}")
    response.raise_for_status()
    return response.json()


def create_application(
    *,
    company: str,
    position: str,
    applied_date: str,
    status: str = "applied",
    notes: str | None = None,
) -> dict[str, Any]:
    """Create a new job application and return the saved record."""
    payload: dict[str, Any] = {
        "company": company,
        "position": position,
        "applied_date": applied_date,
        "status": status,
    }
    if notes:
        payload["notes"] = notes
    response = _client().post("/applications", json=payload)
    response.raise_for_status()
    return response.json()


def update_status(application_id: int, new_status: str) -> dict[str, Any]:
    """Advance or change the status of an existing application."""
    response = _client().patch(
        f"/applications/{application_id}",
        json={"status": new_status},
    )
    response.raise_for_status()
    return response.json()


def delete_application(application_id: int) -> None:
    """Delete an application by ID."""
    response = _client().delete(f"/applications/{application_id}")
    response.raise_for_status()


def health() -> dict[str, str]:
    """Return the API health payload."""
    response = _client().get("/health")
    response.raise_for_status()
    return response.json()
