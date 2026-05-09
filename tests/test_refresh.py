"""Async refresh tests — pytest.mark.anyio with ASGI transport (Session 09).

Tests cover:
  • ASGI transport connectivity (no live server needed)
  • Bounded concurrency: all jobs processed
  • Idempotency: duplicate keys skipped in-memory
"""
from __future__ import annotations

import httpx
import pytest

from app.main import app as fastapi_app
from scripts.refresh import ApplicationRefresher, RefreshJob, _seen, _mark_done


# ---------------------------------------------------------------------------
# 1. ASGI transport — hits real FastAPI routes without a live server
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_health_via_asgi_transport():
    """Confirm ASGI transport reaches the health endpoint (no live server)."""
    transport = httpx.ASGITransport(app=fastapi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


@pytest.mark.anyio
async def test_refresh_endpoint_via_asgi_transport():
    """Refresh endpoint returns 404 for non-existent app (correct contract)."""
    transport = httpx.ASGITransport(app=fastapi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        resp = await client.post(
            "/applications/99999/refresh",
            json={"application_id": 99999},
            headers={"X-Trace-Id": "anyio-test", "Idempotency-Key": "test-idem-1"},
        )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 2. Bounded concurrency — all jobs processed
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_refresher_processes_all_jobs():
    """Refresher dispatches a _send call for every non-duplicate job."""
    processed: list[int] = []

    class _TestRefresher(ApplicationRefresher):
        async def _send(self, job, idem_key, client):  # type: ignore[override]
            processed.append(job.application_id)

    refresher = _TestRefresher(base_url="http://testserver", max_concurrency=2)
    # Use unique IDs that won't collide with the in-memory seen set from other tests.
    jobs = [RefreshJob(application_id=app_id) for app_id in [9901, 9902, 9903]]

    # Clear only the keys we're about to use
    for jid in [9901, 9902, 9903]:
        from datetime import date
        _seen.discard(f"refresh:app:{jid}:{date.today()}")

    await refresher.refresh(jobs)
    assert sorted(processed) == [9901, 9902, 9903]


# ---------------------------------------------------------------------------
# 3. Idempotency — duplicate job skipped
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_refresher_skips_duplicate_idempotency_key():
    """Two jobs with the same application_id share an idempotency key; only one runs."""
    processed: list[int] = []

    class _TestRefresher(ApplicationRefresher):
        async def _send(self, job, idem_key, client):  # type: ignore[override]
            processed.append(job.application_id)

    refresher = _TestRefresher(base_url="http://testserver", max_concurrency=2, redis_client=None)
    from datetime import date
    dup_key = f"refresh:app:8001:{date.today()}"
    _seen.discard(dup_key)  # start clean

    jobs = [RefreshJob(application_id=8001), RefreshJob(application_id=8001)]
    await refresher.refresh(jobs)

    # Both share the same idem_key → only the first proceeds
    assert len(processed) == 1
    assert processed[0] == 8001


# ---------------------------------------------------------------------------
# 4. _mark_done helper — in-memory path
# ---------------------------------------------------------------------------

def test_mark_done_first_call_returns_true():
    key = "test:mark:done:unique"
    _seen.discard(key)
    assert _mark_done(key, redis_client=None) is True


def test_mark_done_second_call_returns_false():
    key = "test:mark:done:duplicate"
    _seen.discard(key)
    _mark_done(key, redis_client=None)
    assert _mark_done(key, redis_client=None) is False
