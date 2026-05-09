# EX3 Implementation Notes

## Architecture Overview

```
┌──────────────────┐   HTTP    ┌───────────────────┐
│  Streamlit UI    │ ────────► │  FastAPI backend   │
│  (EX2 – port     │           │  (EX1 – port 8000) │
│   8501)          │           │  SQLite via        │
└──────────────────┘           │  SQLModel/Alembic  │
                               └────────┬───────────┘
                                        │ Redis
                               ┌────────▼───────────┐
                               │  Redis 7-alpine     │
                               │  • rate-limit keys  │
                               │  • idempotency TTL  │
                               └────────▲───────────┘
                                        │
                               ┌────────┴───────────┐
                               │  Arq worker         │
                               │  (app/worker.py)    │
                               │  pings stale apps   │
                               └────────────────────┘
```

Four cooperating components:
1. **FastAPI** — REST API + JWT auth + refresh endpoint
2. **SQLite/SQLModel/Alembic** — persistence layer (EX1 Session 04 upgrade)
3. **Streamlit** — user-facing dashboard (EX2)
4. **Arq worker** — fourth microservice; background refresh jobs via Redis

---

## Session 09 – Async Refresh Deliverable

### How it works

`scripts/refresh.py` fetches applications in `applied`/`screening` status that
are older than N days, then fans out one POST per application to
`/applications/{id}/refresh` using:

- `asyncio.Semaphore` — bounded concurrency (default 4 concurrent requests)
- `tenacity.AsyncRetrying` — up to 3 attempts with exponential-jitter backoff
- Redis `SET NX EX 86400` — idempotency key per `app_id + date`; in-memory
  fallback when Redis is unavailable

### Log excerpt (redis-backed run)

```
INFO refresh starting refresh batch jobs=2 concurrency=4
INFO refresh idempotency.backend=redis url=redis://localhost:6379/0
INFO refresh refresh.complete app=1 status=202 idem=refresh:app:1:2026-05-09
INFO refresh refresh.complete app=2 status=202 idem=refresh:app:2:2026-05-09
INFO refresh refresh.done
```

Second run on the same day (idempotency in action):

```
INFO refresh starting refresh batch jobs=2 concurrency=4
INFO refresh refresh.skip.duplicate app=1 key=refresh:app:1:2026-05-09
INFO refresh refresh.skip.duplicate app=2 key=refresh:app:2:2026-05-09
INFO refresh refresh.done
```

### Redis key inspection

```bash
redis-cli KEYS "refresh:app:*"
# 1) "refresh:app:1:2026-05-09"
# 2) "refresh:app:2:2026-05-09"

redis-cli TTL "refresh:app:1:2026-05-09"
# (integer) 85823   ← expires in ~24 h
```

---

## Session 10 – Docker Compose

Single command to launch the full stack:

```bash
docker compose up --build
```

Services: **api** (port 8000), **redis** (port 6379), **worker** (Arq, no port).

Health check after startup:

```bash
curl http://localhost:8000/health
# {"status":"ok","app":"Job Application Tracker"}
```

See `docs/runbooks/compose.md` for full step-by-step.

---

## Session 11 – Security Baseline

### Credentials

Passwords are hashed with **bcrypt** (cost 12) at application startup.
No plaintext is stored anywhere.

| Username | Role(s)       | Password   |
|----------|---------------|------------|
| `admin`  | admin, user   | `secret`   |
| `user`   | user          | `password` |

### JWT configuration

Settings (via `JOB_TRACKER_` prefix, read from `.env`):

| Variable                       | Default                    | Notes                        |
|-------------------------------|----------------------------|------------------------------|
| `JOB_TRACKER_JWT_SECRET`      | `change-me-before-any-real-deployment-please` | **Rotate before any deploy** |
| `JOB_TRACKER_JWT_ISSUER`      | `job-tracker`              |                              |
| `JOB_TRACKER_JWT_AUDIENCE`    | `job-tracker-clients`      |                              |
| `JOB_TRACKER_JWT_EXPIRY_MINUTES` | `30`                    |                              |

Claims in every token: `sub`, `iat`, `exp`, `iss`, `aud`, `roles`.

### Secret rotation steps

1. Generate a new secret:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
2. Update `.env`:
   ```
   JOB_TRACKER_JWT_SECRET=<new-secret>
   ```
3. Restart the API (`docker compose restart api` or `ctrl-c` + `uv run uvicorn …`).
4. All previously issued tokens are immediately invalidated (they were signed with
   the old secret and verification will fail).
5. Users must re-authenticate via `POST /token`.

### Protected route

`GET /admin/stats` requires a valid JWT with `roles` containing `"admin"`.

```bash
# 1. Obtain token
TOKEN=$(curl -s -X POST http://localhost:8000/token \
  -d "username=admin&password=secret" \
  -H "Content-Type: application/x-www-form-urlencoded" | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 2. Call protected route
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/admin/stats

# 3. Confirm unauthenticated request fails (→ 401)
curl -i http://localhost:8000/admin/stats
```

### Security test summary

```
tests/test_security.py::test_login_returns_token              PASSED
tests/test_security.py::test_login_wrong_password_returns_401 PASSED
tests/test_security.py::test_login_unknown_user_returns_401   PASSED
tests/test_security.py::test_admin_stats_requires_token       PASSED
tests/test_security.py::test_admin_stats_with_admin_token     PASSED
tests/test_security.py::test_admin_stats_with_user_token_returns_403  PASSED
tests/test_security.py::test_invalid_token_returns_401        PASSED
tests/test_security.py::test_expired_token_returns_401        PASSED
tests/test_security.py::test_missing_scope_token_returns_403  PASSED
```

---

## EX3 Enhancement — Weekly Digest

`scripts/digest.py` generates a Markdown summary of all applications
grouped by status using a direct SQL query via SQLModel.

```bash
uv run python scripts/digest.py              # writes docs/digest.md
uv run python scripts/digest.py --stdout     # print to terminal
```

Sample output (truncated):

```markdown
# Job Application Digest — 2026-05-09

**Total applications tracked:** 5

## 📝 Applied (1)

| Company | Position       | Applied    | Notes |
|---------|----------------|------------|-------|
| Linear  | Full-Stack Eng | 2026-05-04 |       |

## 🎯 Interview (1)

| Company | Position        | Applied    | Notes                      |
|---------|-----------------|------------|----------------------------|
| Stripe  | Backend Engineer| 2026-04-25 | Referred by a friend…      |
```

---

## Rubric Checklist

| Requirement | Status |
|-------------|--------|
| FastAPI backend (EX1) | ✅ |
| Persistence layer — SQLite/SQLModel/Alembic (Session 04) | ✅ |
| User-facing interface — Streamlit (EX2) | ✅ |
| Fourth microservice — Arq worker (`app/worker.py`) | ✅ |
| `compose.yaml` with API + Redis + worker | ✅ |
| `docs/runbooks/compose.md` | ✅ |
| `scripts/refresh.py` — bounded concurrency + retries + Redis idempotency | ✅ |
| `pytest.mark.anyio` test for async refresher | ✅ |
| Redis/log trace excerpt | ✅ (above) |
| Hashed credentials (bcrypt) | ✅ |
| JWT-protected route with role checks | ✅ (`GET /admin/stats`) |
| Secret rotation steps | ✅ (above) |
| Tests: expired token, missing scope | ✅ |
| Enhancement with tests | ✅ (digest + `tests/test_digest.py`) |
| Demo script | ✅ (`uv run python -m app.demo`) |
