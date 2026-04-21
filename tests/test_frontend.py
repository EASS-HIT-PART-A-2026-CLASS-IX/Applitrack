"""Tests for the frontend HTTP client (frontend/client.py).

These tests verify that the client functions build correct requests and parse
responses without a live server — all HTTP calls are intercepted by httpx's
built-in MockTransport so no network is required.

Bonus requirement: automates an interface workflow (create → list → update → delete).
"""
from __future__ import annotations

import json
from unittest.mock import patch

import httpx
import pytest

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _response(status_code: int, body) -> httpx.Response:
    """Build a fake httpx.Response with a JSON body."""
    content = json.dumps(body).encode()
    return httpx.Response(status_code, content=content, headers={"content-type": "application/json"})


# ---------------------------------------------------------------------------
# Sample payloads
# ---------------------------------------------------------------------------

SAMPLE = {
    "id": 1,
    "company": "Acme Corp",
    "position": "Software Engineer",
    "status": "applied",
    "applied_date": "2026-04-01",
    "notes": "Referred by Alice.",
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_client_cache():
    """Clear the lru_cache on _client() and _settings() between tests."""
    from frontend import client as c
    c._client.cache_clear()
    c._settings.cache_clear()
    yield
    c._client.cache_clear()
    c._settings.cache_clear()


# ---------------------------------------------------------------------------
# list_applications
# ---------------------------------------------------------------------------

def test_list_applications_returns_parsed_list():
    from frontend.client import list_applications

    mock_transport = httpx.MockTransport(
        lambda request: _response(200, [SAMPLE])
    )
    with patch("frontend.client._client") as mock_get_client:
        mock_get_client.return_value = httpx.Client(
            base_url="http://localhost:8000",
            transport=mock_transport,
        )
        result = list_applications()

    assert isinstance(result, list)
    assert len(result) == 1
    assert result[0]["company"] == "Acme Corp"


def test_list_applications_empty():
    from frontend.client import list_applications

    mock_transport = httpx.MockTransport(
        lambda request: _response(200, [])
    )
    with patch("frontend.client._client") as mock_get_client:
        mock_get_client.return_value = httpx.Client(
            base_url="http://localhost:8000",
            transport=mock_transport,
        )
        result = list_applications()

    assert result == []


# ---------------------------------------------------------------------------
# create_application
# ---------------------------------------------------------------------------

def test_create_application_sends_correct_payload():
    from frontend.client import create_application

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _response(201, SAMPLE)

    mock_transport = httpx.MockTransport(handler)
    with patch("frontend.client._client") as mock_get_client:
        mock_get_client.return_value = httpx.Client(
            base_url="http://localhost:8000",
            transport=mock_transport,
        )
        result = create_application(
            company="Acme Corp",
            position="Software Engineer",
            applied_date="2026-04-01",
            notes="Referred by Alice.",
        )

    assert result["id"] == 1
    assert result["company"] == "Acme Corp"
    sent_body = json.loads(captured[0].content)
    assert sent_body["company"] == "Acme Corp"
    assert sent_body["position"] == "Software Engineer"
    assert sent_body["applied_date"] == "2026-04-01"


# ---------------------------------------------------------------------------
# update_status
# ---------------------------------------------------------------------------

def test_update_status_sends_patch():
    from frontend.client import update_status

    updated = {**SAMPLE, "status": "interview"}
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return _response(200, updated)

    mock_transport = httpx.MockTransport(handler)
    with patch("frontend.client._client") as mock_get_client:
        mock_get_client.return_value = httpx.Client(
            base_url="http://localhost:8000",
            transport=mock_transport,
        )
        result = update_status(1, "interview")

    assert result["status"] == "interview"
    assert captured[0].method == "PATCH"
    assert "/applications/1" in str(captured[0].url)
    assert json.loads(captured[0].content) == {"status": "interview"}


# ---------------------------------------------------------------------------
# delete_application
# ---------------------------------------------------------------------------

def test_delete_application_sends_delete_request():
    from frontend.client import delete_application

    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(204)

    mock_transport = httpx.MockTransport(handler)
    with patch("frontend.client._client") as mock_get_client:
        mock_get_client.return_value = httpx.Client(
            base_url="http://localhost:8000",
            transport=mock_transport,
        )
        delete_application(1)

    assert captured[0].method == "DELETE"
    assert "/applications/1" in str(captured[0].url)


# ---------------------------------------------------------------------------
# Full workflow: create → list → update → delete
# ---------------------------------------------------------------------------

def test_full_workflow():
    """Automates a complete job-application lifecycle through the client layer."""
    from frontend.client import create_application, delete_application, list_applications, update_status

    store: list[dict] = []
    next_id = 1

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal next_id
        path = request.url.path

        if request.method == "POST" and path == "/applications":
            body = json.loads(request.content)
            record = {**body, "id": next_id}
            next_id += 1
            store.append(record)
            return _response(201, record)

        if request.method == "GET" and path == "/applications":
            return _response(200, store)

        if request.method == "PATCH" and path.startswith("/applications/"):
            app_id = int(path.split("/")[-1])
            body = json.loads(request.content)
            for rec in store:
                if rec["id"] == app_id:
                    rec.update(body)
                    return _response(200, rec)
            return _response(404, {"detail": "not found"})

        if request.method == "DELETE" and path.startswith("/applications/"):
            app_id = int(path.split("/")[-1])
            for i, rec in enumerate(store):
                if rec["id"] == app_id:
                    store.pop(i)
                    return httpx.Response(204)
            return _response(404, {"detail": "not found"})

        return _response(404, {"detail": "unexpected"})

    mock_transport = httpx.MockTransport(handler)
    fake_client = httpx.Client(base_url="http://localhost:8000", transport=mock_transport)

    with patch("frontend.client._client", return_value=fake_client):
        # 1. Create
        created = create_application(
            company="Stripe",
            position="Backend Engineer",
            applied_date="2026-04-10",
        )
        assert created["id"] == 1
        assert created["company"] == "Stripe"

        # 2. List — should contain the new entry
        apps = list_applications()
        assert len(apps) == 1
        assert apps[0]["position"] == "Backend Engineer"

        # 3. Advance status to interview
        updated = update_status(1, "interview")
        assert updated["status"] == "interview"

        # 4. Delete
        delete_application(1)
        apps_after = list_applications()
        assert apps_after == []
