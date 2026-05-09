"""Async stale-application refresh worker (Session 09 deliverable).

Fetches applications in 'applied' or 'screening' status that haven't progressed
in N days and POSTs a refresh ping to each — with bounded concurrency, exponential-
jitter retries via tenacity, and Redis-backed idempotency keys to prevent double work.

Usage:
    uv run python scripts/refresh.py run
    uv run python scripts/refresh.py run --limit 5 --stale-days 7
    uv run python scripts/refresh.py run --redis-url redis://localhost:6379/0
"""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is on sys.path when the script is run directly.
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

import httpx
import typer
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

logger = logging.getLogger("refresh")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")

# ---------------------------------------------------------------------------
# Redis-backed idempotency (falls back to in-memory if Redis unavailable)
# ---------------------------------------------------------------------------

_seen: set[str] = set()  # in-memory fallback


def _connect_redis(url: str):
    try:
        import redis as _r  # noqa: PLC0415

        client = _r.from_url(url, decode_responses=True, socket_connect_timeout=2)
        client.ping()
        logger.info("idempotency.backend=redis url=%s", url)
        return client
    except Exception:
        logger.info("idempotency.backend=memory (Redis unavailable)")
        return None


def _mark_done(key: str, redis_client) -> bool:
    """Return True if this key is new (proceed); False if already seen (skip)."""
    if redis_client is not None:
        return bool(redis_client.set(key, "1", nx=True, ex=86_400))  # 24 h TTL
    if key in _seen:
        return False
    _seen.add(key)
    return True


# ---------------------------------------------------------------------------
# Refresh job + refresher class
# ---------------------------------------------------------------------------

@dataclass
class RefreshJob:
    application_id: int
    trace_id: str = "refresh-worker"


class ApplicationRefresher:
    def __init__(
        self,
        base_url: str,
        max_concurrency: int = 4,
        redis_client=None,
    ) -> None:
        self._base_url = base_url
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._redis = redis_client

    async def refresh(self, jobs: Iterable[RefreshJob]) -> None:
        job_list = list(jobs)
        logger.info("refresh.start jobs=%d concurrency=%d", len(job_list), self._semaphore._value)
        async with httpx.AsyncClient(base_url=self._base_url, timeout=10.0) as client:
            tasks = [self._bounded_refresh(job, client) for job in job_list]
            await asyncio.gather(*tasks)
        logger.info("refresh.done")

    async def _bounded_refresh(self, job: RefreshJob, client: httpx.AsyncClient) -> None:
        async with self._semaphore:
            idem_key = f"refresh:app:{job.application_id}:{date.today()}"
            if not _mark_done(idem_key, self._redis):
                logger.info("refresh.skip.duplicate app=%d key=%s", job.application_id, idem_key)
                return
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(3),
                wait=wait_exponential_jitter(initial=0.5, max=4.0),
                retry=retry_if_exception_type(httpx.TransportError),
                reraise=True,
            ):
                with attempt:
                    await self._send(job, idem_key, client)

    async def _send(self, job: RefreshJob, idem_key: str, client: httpx.AsyncClient) -> None:
        resp = await client.post(
            f"/applications/{job.application_id}/refresh",
            json={"application_id": job.application_id},
            headers={
                "X-Trace-Id": job.trace_id,
                "Idempotency-Key": idem_key,
            },
        )
        resp.raise_for_status()
        logger.info(
            "refresh.complete app=%d status=%d idem=%s",
            job.application_id,
            resp.status_code,
            idem_key,
        )


# ---------------------------------------------------------------------------
# Typer CLI
# ---------------------------------------------------------------------------

cli = typer.Typer(help="Async stale-application refresh worker")


@cli.command()
def run(
    base_url: str = typer.Option(
        "http://localhost:8000",
        envvar="JOB_TRACKER_API_BASE_URL",
        help="API base URL",
    ),
    redis_url: str = typer.Option(
        "redis://localhost:6379/0",
        envvar="JOB_TRACKER_REDIS_URL",
        help="Redis URL for idempotency store",
    ),
    limit: int = typer.Option(50, help="Max applications to fetch"),
    concurrency: int = typer.Option(4, help="Max concurrent refresh requests"),
    stale_days: int = typer.Option(7, help="Consider stale after this many days"),
) -> None:
    """Fetch stale applications and POST a refresh ping for each."""
    redis_client = _connect_redis(redis_url)

    stale_cutoff = date.today() - timedelta(days=stale_days)

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        resp = client.get("/applications", params={"limit": limit})
        resp.raise_for_status()
        applications = resp.json()

    jobs = [
        RefreshJob(application_id=a["id"])
        for a in applications
        if a["status"] in ("applied", "screening")
        and date.fromisoformat(a["applied_date"]) < stale_cutoff
    ]

    if not jobs:
        typer.echo("No stale applications found — nothing to refresh.")
        return

    typer.echo(f"Found {len(jobs)} stale application(s). Starting refresh...")
    refresher = ApplicationRefresher(
        base_url=base_url,
        max_concurrency=concurrency,
        redis_client=redis_client,
    )
    asyncio.run(refresher.refresh(jobs))
    typer.echo(f"Done — {len(jobs)} job(s) processed.")


if __name__ == "__main__":
    cli()
