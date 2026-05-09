"""Arq background worker — pings stale applications hourly.

Launch via:
    uv run arq app.worker.WorkerSettings

Or via Docker Compose (see compose.yaml).
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from urllib.parse import urlparse

import httpx
from arq.connections import RedisSettings

from app.config import Settings

logger = logging.getLogger("worker")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")


async def refresh_stale_applications(ctx: dict) -> dict:
    """Fetch applications that are stale (applied/screening, >7 days old) and ping each."""
    settings: Settings = ctx["settings"]
    stale_cutoff = (date.today() - timedelta(days=7)).isoformat()
    processed = 0

    async with httpx.AsyncClient(base_url=settings.api_base_url, timeout=10.0) as client:
        resp = await client.get("/applications", params={"limit": 200})
        if resp.status_code != 200:
            logger.warning("worker could not fetch applications: %s", resp.status_code)
            return {"processed": 0}

        applications = resp.json()
        stale = [
            a for a in applications
            if a["status"] in ("applied", "screening")
            and a["applied_date"] < stale_cutoff
        ]

        for app in stale:
            idem_key = f"worker:refresh:{app['id']}:{date.today()}"
            try:
                await client.post(
                    f"/applications/{app['id']}/refresh",
                    json={"application_id": app["id"]},
                    headers={"X-Trace-Id": "arq-worker", "Idempotency-Key": idem_key},
                )
                processed += 1
                logger.info("worker.refresh app=%d idem=%s", app["id"], idem_key)
            except httpx.HTTPError as exc:
                logger.warning("worker.refresh failed app=%d err=%s", app["id"], exc)

    logger.info("worker.done processed=%d", processed)
    return {"processed": processed}


def _redis_settings() -> RedisSettings:
    parsed = urlparse(Settings().redis_url)
    return RedisSettings(
        host=parsed.hostname or "localhost",
        port=parsed.port or 6379,
    )


class WorkerSettings:
    redis_settings = _redis_settings()
    functions = [refresh_stale_applications]

    async def startup(self, ctx: dict) -> None:
        ctx["settings"] = Settings()
        logger.info("worker.started")

    async def shutdown(self, ctx: dict) -> None:
        ctx.pop("settings", None)
        logger.info("worker.stopped")
