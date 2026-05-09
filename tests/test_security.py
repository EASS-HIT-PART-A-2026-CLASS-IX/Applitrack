"""Security tests — JWT auth, role guards, expiry, and missing-scope paths.

All tests use the conftest `client` fixture so they run against a throwaway
SQLite database (same isolation as the existing test suite).
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.config import Settings
from app.security import create_access_token


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _get_token(client, username: str = "admin", password: str = "secret") -> str:
    resp = client.post(
        "/token",
        data={"username": username, "password": password},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    return resp.json()["access_token"]


# ---------------------------------------------------------------------------
# /token endpoint
# ---------------------------------------------------------------------------

def test_login_returns_token(client):
    resp = client.post(
        "/token",
        data={"username": "admin", "password": "secret"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password_returns_401(client):
    resp = client.post(
        "/token",
        data={"username": "admin", "password": "wrong"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 401


def test_login_unknown_user_returns_401(client):
    resp = client.post(
        "/token",
        data={"username": "nobody", "password": "secret"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# /admin/stats — JWT-protected, role: admin
# ---------------------------------------------------------------------------

def test_admin_stats_requires_token(client):
    """No token → 401."""
    resp = client.get("/admin/stats")
    assert resp.status_code == 401


def test_admin_stats_with_admin_token(client):
    """Admin token → 200 with stats payload."""
    token = _get_token(client, "admin", "secret")
    resp = client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert "total" in body
    assert "by_status" in body
    assert isinstance(body["total"], int)


def test_admin_stats_with_user_token_returns_403(client):
    """User token (role='user', not 'admin') → 403 Forbidden."""
    token = _get_token(client, "user", "password")
    resp = client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_invalid_token_returns_401(client):
    """Garbage token → 401."""
    resp = client.get("/admin/stats", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401


def test_expired_token_returns_401(client):
    """Token with negative expiry → 401 (expired)."""
    settings = Settings()
    token = create_access_token(
        subject="testuser",
        settings=settings,
        roles=["admin"],
        expires_delta=timedelta(seconds=-10),  # already expired
    )
    resp = client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 401


def test_missing_scope_token_returns_403(client):
    """Token with wrong role → 403."""
    settings = Settings()
    token = create_access_token(
        subject="reader",
        settings=settings,
        roles=["readonly"],  # not 'admin'
        expires_delta=timedelta(minutes=30),
    )
    resp = client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
