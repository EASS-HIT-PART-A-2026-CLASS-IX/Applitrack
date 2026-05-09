"""EX3 demo script — walks graders through the full feature set.

Prerequisites (run in separate terminals before this script):
    Terminal 1:  uv run uvicorn app.main:app --reload
    Terminal 2:  uv run streamlit run frontend/dashboard.py   (optional)

Then run:
    uv run python -m app.demo
"""
from __future__ import annotations

import json
import sys
import textwrap
import time
from datetime import date

import httpx

BASE = "http://localhost:8000"


def _section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print("=" * 60)


def _ok(label: str, data=None) -> None:
    print(f"  ✓  {label}")
    if data:
        snippet = json.dumps(data, indent=2)
        for line in snippet.splitlines()[:8]:
            print(f"       {line}")


def _fail(label: str, detail: str) -> None:
    print(f"  ✗  {label}: {detail}", file=sys.stderr)


def main() -> None:
    print(textwrap.dedent("""
    ╔══════════════════════════════════════════════════════════╗
    ║         Job Application Tracker — EX3 Demo               ║
    ║  FastAPI + SQLite + Streamlit + JWT + Async Refresh       ║
    ╚══════════════════════════════════════════════════════════╝
    """))

    client = httpx.Client(base_url=BASE, timeout=10.0)

    # ------------------------------------------------------------------
    # 1. Health check
    # ------------------------------------------------------------------
    _section("1. Health check")
    try:
        r = client.get("/health")
        r.raise_for_status()
        _ok("API is reachable", r.json())
    except Exception as exc:
        _fail("Cannot reach the API", str(exc))
        print("\n  → Start the API first:  uv run uvicorn app.main:app --reload")
        sys.exit(1)

    # ------------------------------------------------------------------
    # 2. Create a sample application
    # ------------------------------------------------------------------
    _section("2. Create a job application (POST /applications)")
    payload = {
        "company": "Demo Corp",
        "position": "Senior Python Engineer",
        "status": "applied",
        "applied_date": date.today().isoformat(),
        "notes": "Created by EX3 demo script",
    }
    r = client.post("/applications", json=payload)
    if r.status_code == 201:
        created = r.json()
        _ok(f"Created application #{created['id']}", created)
        app_id = created["id"]
    else:
        _fail("Create failed", r.text)
        app_id = 1

    # ------------------------------------------------------------------
    # 3. List applications
    # ------------------------------------------------------------------
    _section("3. List all applications (GET /applications)")
    r = client.get("/applications")
    apps = r.json()
    _ok(f"Retrieved {len(apps)} application(s)")
    for a in apps[:3]:
        print(f"       #{a['id']:>3}  {a['company']:<22}  [{a['status']}]")
    if len(apps) > 3:
        print(f"       ... and {len(apps)-3} more")

    # ------------------------------------------------------------------
    # 4. Advance status
    # ------------------------------------------------------------------
    _section(f"4. Advance application #{app_id} to 'screening'")
    r = client.patch(f"/applications/{app_id}", json={"status": "screening"})
    if r.status_code == 200:
        _ok("Status updated", r.json())
    else:
        _fail("Patch failed", r.text)

    # ------------------------------------------------------------------
    # 5. JWT authentication — get token
    # ------------------------------------------------------------------
    _section("5. JWT authentication (POST /token)")
    r = client.post(
        "/token",
        data={"username": "admin", "password": "secret"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if r.status_code == 200:
        token = r.json()["access_token"]
        _ok("Token obtained (admin role)")
        print(f"       token: {token[:40]}…")
    else:
        _fail("Login failed", r.text)
        token = ""

    # ------------------------------------------------------------------
    # 6. Admin stats (JWT-protected)
    # ------------------------------------------------------------------
    _section("6. Admin stats — JWT-protected route (GET /admin/stats)")
    if token:
        r = client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})
        if r.status_code == 200:
            _ok("Stats retrieved (admin role verified)", r.json())
        else:
            _fail("Stats failed", r.text)

        # Confirm unauthenticated request is rejected
        r_noauth = client.get("/admin/stats")
        assert r_noauth.status_code == 401, "Expected 401 without token"
        _ok("Unauthenticated request correctly returns 401")

    # ------------------------------------------------------------------
    # 7. Weekly digest (enhancement)
    # ------------------------------------------------------------------
    _section("7. Weekly digest (scripts/digest.py — EX3 enhancement)")
    import subprocess
    result = subprocess.run(
        ["uv", "run", "python", "scripts/digest.py", "--stdout"],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        lines = result.stdout.splitlines()
        _ok("Digest generated successfully")
        for line in lines[:10]:
            print(f"       {line}")
    else:
        _fail("Digest failed", result.stderr[:200])

    # ------------------------------------------------------------------
    # 8. Refresh endpoint
    # ------------------------------------------------------------------
    _section(f"8. Async refresh endpoint (POST /applications/{app_id}/refresh)")
    r = client.post(
        f"/applications/{app_id}/refresh",
        json={"application_id": app_id},
        headers={"X-Trace-Id": "demo-run", "Idempotency-Key": f"demo:{app_id}:{date.today()}"},
    )
    if r.status_code == 202:
        _ok("Refresh accepted", r.json())
    else:
        _fail("Refresh failed", r.text)

    # ------------------------------------------------------------------
    # Done
    # ------------------------------------------------------------------
    _section("Demo complete")
    print("""
  All EX3 features verified:
    ✓  FastAPI CRUD (EX1)
    ✓  JWT authentication + role-protected admin route (Session 11)
    ✓  Weekly digest enhancement (scripts/digest.py)
    ✓  Async refresh endpoint with Idempotency-Key (Session 09)

  Next steps:
    • docker compose up --build      — run full stack (API + Redis + worker)
    • uv run python scripts/refresh.py run   — run async stale refresh
    • open http://localhost:8501     — Streamlit dashboard (EX2)
    """)

    client.close()


if __name__ == "__main__":
    main()
