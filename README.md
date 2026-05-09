# Job Application Tracker

A full-stack job search tracker built across EX1 (FastAPI backend), EX2 (Streamlit dashboard), and EX3 (JWT auth, async worker, Docker Compose, weekly digest).

Built for **EX1, EX2 & EX3 - Engineering of Advanced Software Solutions** using FastAPI, Pydantic v2, SQLModel, SQLite, Alembic, Streamlit, httpx, pytest, bcrypt, PyJWT, Redis, Arq, Typer, and Docker.

---

## About the Application

The **Job Application Tracker** lets you manage every stage of your job search - from the first application email to a signed offer letter. The backend is a thin, domain-focused REST API; the frontend is a Streamlit dashboard that talks to it over HTTP and never touches the database directly.

Status lifecycle: `applied -> screening -> interview -> offer`, or `rejected` / `withdrawn` at any point.

The service is designed as **microservice #1** in a larger system (EX3 multi-service architecture): the HTTP contract is stable, the storage layer is swappable, and the validation logic is portable.

---

## Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| API framework | **FastAPI 0.115+** | Path operations, OpenAPI docs, status codes |
| Data validation | **Pydantic v2** | Request/response schemas, field validators |
| ORM / models | **SQLModel 0.0.38+** | Unified Pydantic + SQLAlchemy table definitions |
| Database | **SQLite** (file-based) | Zero-config persistence for local dev |
| Migrations | **Alembic 1.13+** | Schema versioning and reproducible upgrades |
| Dashboard | **Streamlit** | Browser-based UI - list, filter, add, update, export |
| HTTP client | **httpx** | Typed client used by the dashboard |
| Package manager | **uv** | Fast, lock-file-based dependency management |
| Testing | **pytest + TestClient** | Isolated per-test SQLite databases + mocked client tests |
| Containerisation | **Docker + Compose** | Single-command stack: API + Redis + worker |
| Auth | **bcrypt + PyJWT** | Hashed credentials, signed JWTs with role claims |
| Caching / queue | **Redis + Arq** | Idempotency keys, background worker |
| CLI scripts | **Typer** | Async refresh worker, weekly digest |

---

## Features

- **Full CRUD** - list, create, read, update (PATCH), delete for job applications
- **Status lifecycle** - six discrete stages enforced by an enum validator
- **Field validation** - whitespace normalisation, future-date guard, required-field checks, max-length limits
- **Partial updates** - PATCH only writes fields you supply (`exclude_unset=True`)
- **SQLite persistence** - data survives server restarts, stored in `data/applications.db`
- **Alembic migrations** - schema history tracked; no manual `CREATE TABLE` needed
- **Hermetic tests** - every test gets a throwaway SQLite file via `tmp_path`; tests never touch the dev database
- **Interactive docs** - Swagger UI at `/docs`, ReDoc at `/redoc`, machine-readable schema at `/openapi.json`
- **Seed script** - populate the database with 5 realistic sample applications for demos
- **REST Client playground** - `applications.http` for VS Code REST Client / JetBrains HTTP Client
- **JWT authentication** - `POST /token` issues signed tokens; `GET /admin/stats` requires admin role
- **Async refresh worker** - `scripts/refresh.py` fans out stale-application pings with bounded concurrency, retries, and Redis idempotency
- **Weekly digest** - `scripts/digest.py` generates a Markdown summary of all applications grouped by status
- **Docker Compose** - `compose.yaml` boots API + Redis + Arq worker in one command

---

## Database Model

**Table:** `applications`

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | `INTEGER` | PRIMARY KEY, auto-increment | Server-assigned |
| `company` | `VARCHAR(200)` | NOT NULL | Stripped of whitespace |
| `position` | `VARCHAR(200)` | NOT NULL | Stripped of whitespace |
| `status` | `ENUM` | NOT NULL, default `applied` | One of six values |
| `applied_date` | `DATE` | NOT NULL | Cannot be in the future |
| `notes` | `VARCHAR(2000)` | NULL | Optional free-text field |

**Status enum values:**

```
applied -> screening -> interview -> offer
                                  \-> rejected
                  \-> withdrawn  (any stage)
```

---

## Project Structure

```
Project/
+-- .env                             # Local environment overrides (not committed)
+-- .env.example                     # Template - copy to .env on first setup
+-- .gitignore
+-- alembic.ini                      # Alembic configuration
+-- applications.http                # REST Client playground (bonus)
+-- compose.yaml                     # EX3 - Docker Compose: api + redis + worker
+-- Dockerfile
+-- pyproject.toml                   # Project metadata + dependencies
+-- uv.lock                          # Locked dependency versions (commit this)
|
+-- app/                             # Backend package
|   +-- __init__.py
|   +-- auth.py                      # EX3 - POST /token router (JWT issuance)
|   +-- config.py                    # Pydantic Settings (JOB_TRACKER_* env vars)
|   +-- database.py                  # Engine, get_session, init_db
|   +-- demo.py                      # EX3 - demo entry point (uv run python -m app.demo)
|   +-- dependencies.py              # FastAPI DI wiring (RepositoryDep)
|   +-- main.py                      # FastAPI app + CORS + all route handlers
|   +-- models.py                    # SQLModel table + Pydantic schemas
|   +-- repository_db.py             # SQLite-backed CRUD (swappable interface)
|   +-- security.py                  # EX3 - bcrypt hashing, JWT helpers, require_role()
|   +-- worker.py                    # EX3 - Arq background worker (stale-app refresh)
|
+-- frontend/                        # EX2 - Streamlit dashboard
|   +-- __init__.py
|   +-- client.py                    # Typed httpx wrapper for the API
|   +-- dashboard.py                 # Streamlit page (list, filter, add, update, export)
|
+-- tests/
|   +-- __init__.py
|   +-- conftest.py                  # engine / session / client fixtures (per-test DB)
|   +-- test_applications.py         # 24 tests - all backend endpoints and edge cases
|   +-- test_digest.py               # EX3 - 9 tests - weekly digest enhancement
|   +-- test_frontend.py             # 6 tests - client layer (mocked httpx transport)
|   +-- test_refresh.py              # EX3 - 6 tests - async refresh + anyio + ASGI transport
|   +-- test_security.py             # EX3 - 9 tests - JWT auth, role guards, expiry
|
+-- scripts/
|   +-- __init__.py
|   +-- digest.py                    # EX3 - weekly Markdown digest CLI (Typer)
|   +-- export_openapi.py            # Export openapi.json to contracts/
|   +-- refresh.py                   # EX3 - async stale-app refresh CLI (Typer)
|   +-- seed_db.py                   # Seed 5 sample applications (idempotent)
|
+-- docs/                            # EX3 - graded documentation
|   +-- EX3-notes.md                 # Architecture, telemetry excerpts, security notes
|   +-- runbooks/
|       +-- compose.md               # How to launch, verify, and test the Compose stack
|
+-- migrations/
|   +-- env.py                       # Alembic env (reads URL from app settings)
|   +-- script.py.mako               # Migration file template
|   +-- versions/
|       +-- 119ee483df13_create_applications_table.py
|
+-- data/                            # SQLite database files - gitignored
    +-- applications.db              # Created on first alembic upgrade / app start
```

---

## Quick Start

### Prerequisites

```bash
# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh
exec "$SHELL" -l          # reload shell so uv is on PATH

# Install Python 3.12
uv python install 3.12
```

### First-time setup

```bash
# 1. Enter the project directory
cd "Engineering of Advanced Software Solutions/Project"

# 2. Install all dependencies (creates .venv automatically)
uv sync

# 3. Copy the env template
cp .env.example .env

# 4. Apply the database migration (creates data/applications.db)
uv run alembic upgrade head
```

---

## Run the API

```bash
uv run uvicorn app.main:app --reload
```

| URL | Description |
|-----|-------------|
| `http://127.0.0.1:8000/docs` | Interactive Swagger UI (try endpoints live) |
| `http://127.0.0.1:8000/redoc` | ReDoc documentation |
| `http://127.0.0.1:8000/health` | Health check |
| `http://127.0.0.1:8000/applications` | List all applications |

---

## Run the Streamlit Dashboard (EX2)

The dashboard is a separate process that talks to the API over HTTP. Run both side-by-side in two terminals:

**Terminal 1 - API backend**
```bash
uv run uvicorn app.main:app --reload
```

**Terminal 2 - Streamlit dashboard**
```bash
uv run streamlit run frontend/dashboard.py
```

Then open **http://localhost:8501** in your browser.

> Tip: seed some sample data first so the dashboard has entries to display:
> ```bash
> uv run python -m scripts.seed_db
> ```

### Dashboard features

| Feature | Where |
|---------|-------|
| Summary metrics (total, active pipeline, offers, rejections) | Top of the page |
| Filter by status and search by company / position | Sidebar |
| Scrollable applications table | Main area |
| Add a new application | "Add new application" expander |
| Update an application's status | "Update application status" expander |
| Delete an application | "Delete application" expander |
| **Export visible applications to CSV** | "Export to CSV" section (small extra) |

---

## Main Endpoints

| Method | Path | Auth | Status | Description |
|--------|------|------|--------|-------------|
| `GET` | `/health` | none | 200 | Service health check |
| `POST` | `/token` | none | 200 | Obtain a JWT access token |
| `GET` | `/applications` | none | 200 | List all applications (supports `skip`/`limit`) |
| `POST` | `/applications` | none | 201 | Create a new application |
| `GET` | `/applications/{id}` | none | 200 / 404 | Get a specific application |
| `PATCH` | `/applications/{id}` | none | 200 / 404 | Partially update (status, notes, etc.) |
| `DELETE` | `/applications/{id}` | none | 204 / 404 | Delete an application |
| `POST` | `/applications/{id}/refresh` | none | 202 / 404 | Worker ping - stale-check acknowledgement |
| `GET` | `/admin/stats` | JWT (admin) | 200 / 401 / 403 | Application statistics by status |

### Request / Response example

**POST /applications**
```json
{
  "company": "Stripe",
  "position": "Backend Engineer",
  "status": "applied",
  "applied_date": "2026-03-15",
  "notes": "Referred by a friend."
}
```

**Response 201**
```json
{
  "id": 1,
  "company": "Stripe",
  "position": "Backend Engineer",
  "status": "applied",
  "applied_date": "2026-03-15",
  "notes": "Referred by a friend."
}
```

**PATCH /applications/1** (advance to interview stage)
```json
{ "status": "interview" }
```

**Response 200**
```json
{
  "id": 1,
  "company": "Stripe",
  "position": "Backend Engineer",
  "status": "interview",
  "applied_date": "2026-03-15",
  "notes": "Referred by a friend."
}
```

### Valid status values

| Value | Meaning |
|-------|---------|
| `applied` | Application submitted (default) |
| `screening` | HR / phone screen scheduled |
| `interview` | Technical or on-site interview |
| `offer` | Offer received |
| `rejected` | Rejected at any stage |
| `withdrawn` | Withdrawn by the applicant |

---

## Tests

```bash
# Run all tests with verbose output
uv run pytest tests -v

# Run with summary only
uv run pytest tests -q

# Run only backend tests
uv run pytest tests/test_applications.py -v

# Run only frontend client tests (bonus)
uv run pytest tests/test_frontend.py -v
```

The test suite has **54 tests** covering:

| File | Area | Tests |
|------|------|-------|
| `test_applications.py` | Health endpoint | 1 |
| `test_applications.py` | List applications | 2 |
| `test_applications.py` | Create - happy path | 6 |
| `test_applications.py` | Create - validation failures | 6 |
| `test_applications.py` | Read by ID | 2 |
| `test_applications.py` | Update (PATCH) | 4 |
| `test_applications.py` | Delete | 3 |
| `test_frontend.py` | Client - list | 2 |
| `test_frontend.py` | Client - create | 1 |
| `test_frontend.py` | Client - update status | 1 |
| `test_frontend.py` | Client - delete | 1 |
| `test_frontend.py` | Full lifecycle workflow | 1 |
| `test_security.py` | Login - happy path + wrong credentials | 3 |
| `test_security.py` | JWT role guard (401 / 403) | 4 |
| `test_security.py` | Expired token + missing scope | 2 |
| `test_refresh.py` | ASGI transport (anyio) | 2 |
| `test_refresh.py` | Bounded concurrency + idempotency (anyio) | 2 |
| `test_refresh.py` | `_mark_done` helper | 2 |
| `test_digest.py` | `_build_digest` pure function | 5 |
| `test_digest.py` | Typer CLI (stdout + file output) | 4 |

**Backend test isolation:** each test gets a brand-new SQLite database via pytest's `tmp_path` fixture. The FastAPI `get_session` dependency is overridden to point at that throwaway database. No shared state, no cleanup required.

**Frontend test isolation:** all HTTP calls are intercepted by `httpx.MockTransport`  no live server or network required.

**Async test isolation:** `test_refresh.py` uses `@pytest.mark.anyio` with `httpx.ASGITransport`  FastAPI is called in-process with no live server.

---

## Seed Sample Data

```bash
uv run python -m scripts.seed_db
```

Populates the database with 5 applications across different status stages for demo purposes. Safe to re-run - skips if data already exists.

---

## REST Client Playground

Open `applications.http` in **VS Code** (with the [REST Client extension](https://marketplace.visualstudio.com/items?itemName=humao.rest-client)) or any **JetBrains** IDE. It contains ready-to-run requests for every endpoint, including error scenarios (future date, invalid status).

---

## Docker

```bash
# Build the image
docker build -t job-tracker .

# Run the container (applies migrations automatically on start)
docker run --rm -p 8000:8000 --name job-tracker job-tracker

# Stop the container
docker stop job-tracker
```

The container's CMD runs `alembic upgrade head` before starting uvicorn, so the database is always up-to-date.

---

## Alembic Migration Commands

```bash
# Apply all pending migrations (run once after setup, and after any new migration)
uv run alembic upgrade head

# Check current schema version
uv run alembic current

# Show migration history
uv run alembic history --verbose

# Generate a new migration after changing models.py
uv run alembic revision --autogenerate -m "describe your change"

# Roll back one migration
uv run alembic downgrade -1
```

---

## EX1 Submission Checklist

| Requirement | Status | Notes |
|-------------|--------|-------|
| CRUD endpoints for core resource | done | list, create, read, update (PATCH), delete at `/applications` |
| In-memory data layer | done | Session 03 baseline was in-memory |
| SQLite persistence (Session 04) | done | `repository_db.py` + SQLModel + Alembic |
| Pydantic v2 validation | done | Status enum, future-date guard, whitespace strip, length limits |
| pytest + TestClient | done | 24 tests, isolated per-test databases |
| README | done | This document |
| uv environment setup documented | done | Quick Start section above |
| Docker packaging | done | `Dockerfile` with `alembic upgrade head` on startup |
| Seed script (bonus +5) | done | `scripts/seed_db.py`  idempotent, 5 realistic applications |
| `.http` playground (bonus) |  | `applications.http`  covers all endpoints and error cases |

---

## EX2 Submission Checklist

| Requirement | Status | Notes |
|-------------|--------|-------|
| Reuse EX1 API as-is | Done | API contract unchanged; only CORS middleware added |
| List existing entries in under a minute | Done | Streamlit dashboard shows all applications on load |
| Add a new entry in under a minute | Done | "Add new application" expander with a guided form |
| One small extra | Done | **Export to CSV** - download filtered applications as a `.csv` file |
| Side-by-side run documentation | Done | "Run the Streamlit Dashboard" section above |
| Bonus: automate one interface workflow | Done | `tests/test_frontend.py`  6 tests including a full lifecycle workflow via mocked httpx |

---

## Suggested Demo Flow

1. **Start the server**
   ```bash
   uv run uvicorn app.main:app --reload
   ```

2. **Open Swagger UI** at `http://127.0.0.1:8000/docs`  show the auto-generated docs and schemas

3. **Seed sample data**
   ```bash
   uv run python -m scripts.seed_db
   ```

4. **List all applications** - `GET /applications`  show the 5 seeded records

5. **Create a new application** via Swagger or curl:
   ```bash
   curl -s -X POST http://localhost:8000/applications \
     -H "Content-Type: application/json" \
     -d '{"company":"Anthropic","position":"Software Engineer","applied_date":"2026-03-01"}' | python -m json.tool
   ```

6. **Advance status** - `PATCH /applications/{id}` with `{"status": "interview"}`

7. **Trigger a validation error** - try creating with `"applied_date": "2099-01-01"`  422

8. **Delete an application** - `DELETE /applications/{id}`  204, then GET - 404

9. **Run tests** to prove everything is wired correctly:
   ```bash
   uv run pytest tests -v
   ```

10. **Show the database file** - open `data/applications.db` in DB Browser for SQLite to prove real persistence

### EX2 Demo extension (Streamlit dashboard)

11. **Open the dashboard** - in a second terminal:
    ```bash
    uv run streamlit run frontend/dashboard.py
    ```
    Navigate to **http://localhost:8501**

12. **Observe metrics** - total applications, active pipeline, offer/rejection counts update live

13. **Filter by status** - use the sidebar multiselect to narrow down to `interview` or `offer`

14. **Add an application** - expand "Add new application", fill in the form, click Save - the table refreshes automatically

15. **Advance a status** - expand "Update application status", pick the entry, choose `interview`, click Apply

16. **Export to CSV** - scroll to "Export to CSV" and click the download button - open the file in a spreadsheet

### EX3 Demo (automated)

```bash
uv run python -m app.demo
```

Or step through manually:

17. **Get a JWT token** - `POST /token` with `username=admin&password=secret`

18. **Admin stats** - `GET /admin/stats` with the token - totals by status; without token - 401

19. **Weekly digest** - `uv run python scripts/digest.py --stdout`  Markdown table in the terminal

20. **Async refresh** - `uv run python scripts/refresh.py run --stale-days 0`  log shows idempotency keys; run twice to see duplicates skipped

21. **Full stack via Compose** - `docker compose up --build`  all three services healthy

---

## Environment Variables

All settings use the `JOB_TRACKER_` prefix and can be set in `.env` or as shell environment variables.

| Variable | Default | Description |
|----------|---------|-------------|
| `JOB_TRACKER_APP_NAME` | `Job Application Tracker` | Appears in `/health` and OpenAPI title |
| `JOB_TRACKER_DEFAULT_PAGE_SIZE` | `20` | Reserved for future pagination |
| `JOB_TRACKER_FEATURE_PREVIEW` | `false` | Feature flag for unreleased functionality |
| `JOB_TRACKER_DATABASE_URL` | `sqlite:///./data/applications.db` | SQLAlchemy connection string |
| `JOB_TRACKER_API_BASE_URL` | `http://localhost:8000` | Base URL used by the Streamlit dashboard and worker |
| `JOB_TRACKER_TRACE_ID` | `ui-streamlit` | X-Trace-Id header sent by the dashboard |
| `JOB_TRACKER_JWT_SECRET` | *(see .env.example)* | **Rotate before any shared use** - signs all tokens |
| `JOB_TRACKER_JWT_ISSUER` | `job-tracker` | JWT `iss` claim |
| `JOB_TRACKER_JWT_AUDIENCE` | `job-tracker-clients` | JWT `aud` claim |
| `JOB_TRACKER_JWT_EXPIRY_MINUTES` | `30` | Token lifetime in minutes |
| `JOB_TRACKER_REDIS_URL` | `redis://localhost:6379/0` | Redis connection string (rate limiting + idempotency) |
| `JOB_TRACKER_RATE_LIMIT_PER_MINUTE` | `60` | Max requests per IP per minute |
| `JOB_TRACKER_REFRESH_MAX_CONCURRENCY` | `4` | Async refresh worker concurrency cap |

---

## EX3 - Docker Compose (Full Stack)

Runs the API, Redis, and background worker together:

```bash
docker compose up --build
```

| Service | Port | Description |
|---------|------|-------------|
| `api` | 8000 | FastAPI + Alembic migrations on startup |
| `redis` | 6379 | Redis 7 Alpine - idempotency keys + rate limiting |
| `worker` |  | Arq background worker - pings stale applications |

Verify the stack is healthy:

```bash
curl http://localhost:8000/health
docker exec project-redis-1 redis-cli ping   # PONG
docker compose logs worker
```

See `docs/runbooks/compose.md` for the full step-by-step runbook.

---

## EX3 - JWT Authentication

```bash
# 1. Get a token (admin role)
curl -s -X POST http://localhost:8000/token \
  -d "username=admin&password=secret" \
  -H "Content-Type: application/x-www-form-urlencoded"

# 2. Call the protected admin stats route
curl -H "Authorization: Bearer <token>" http://localhost:8000/admin/stats

# 3. Wrong role - 403
curl -s -X POST http://localhost:8000/token \
  -d "username=user&password=password" \
  -H "Content-Type: application/x-www-form-urlencoded"
curl -H "Authorization: Bearer <user-token>" http://localhost:8000/admin/stats
```

Token claims: `sub`, `iat`, `exp`, `iss`, `aud`, `roles`. Rotate `JOB_TRACKER_JWT_SECRET`  see `docs/EX3-notes.md`.

---

## EX3 - CLI Scripts

```bash
# Async stale-application refresh (Session 09)
uv run python scripts/refresh.py run
uv run python scripts/refresh.py run --stale-days 0   # treat all as stale

# Weekly digest - Markdown summary grouped by status (enhancement)
uv run python scripts/digest.py --stdout
uv run python scripts/digest.py              # writes docs/digest.md

# Full EX3 demo walkthrough
uv run python -m app.demo
```

---

## EX3 Submission Checklist

| Requirement | Status | Notes |
|-------------|--------|-------|
| Three cooperating services | done | FastAPI + SQLite + Streamlit |
| Fourth microservice | done | Arq background worker (`app/worker.py`) |
| `compose.yaml` (API + Redis + worker) | done | `docker compose up --build` |
| `docs/runbooks/compose.md` | done | Full launch and verify runbook |
| `scripts/refresh.py` - bounded concurrency + retries + Redis idempotency | done | Session 09 deliverable |
| `pytest.mark.anyio` test with ASGI transport | done | `tests/test_refresh.py` |
| Redis/log trace excerpt | done | `docs/EX3-notes.md` |
| Hashed credentials (bcrypt) | done | `app/security.py` |
| JWT-protected route with role checks | done | `GET /admin/stats` requires `admin` role |
| Expired token + missing scope tests | done | `tests/test_security.py` |
| Secret rotation steps | done | `docs/EX3-notes.md` |
| Enhancement with tests | done | Weekly digest (`scripts/digest.py` + `tests/test_digest.py`) |
| Demo script | done | `uv run python -m app.demo` |

---

## Architecture Notes

### Repository pattern

`app/repository_db.py` exposes a stable interface (`list / create / get / update / delete`). The FastAPI routes in `main.py` only call repository methods - they never touch SQLAlchemy directly. This boundary means:

- **Storage swaps are drop-in** - replacing SQLite with PostgreSQL only changes `repository_db.py` and the `DATABASE_URL` env var
- **Tests are clean** - the SQLModel session is injected via FastAPI's dependency override, so tests get a real (but throwaway) database without mocking anything
- **Routes never change** - the HTTP contract is frozen; EX3's multi-service architecture can consume it as-is

### Frontend layer (EX2)

`frontend/client.py` wraps every API endpoint in a typed Python function - the dashboard imports these functions and never constructs raw HTTP requests. This means:

- **One place to change** - base URL, timeout, and headers are set once in `UISettings`
- **Testable in isolation** - `httpx.MockTransport` intercepts calls in `test_frontend.py` with no live server needed
- **Dashboard stays readable** - `dashboard.py` only calls `list_applications()`, `create_application(...)`, etc.

### Session 03 - Session 04 upgrade path taken

| Before (Session 03) | After (Session 04, this commit) |
|---------------------|---------------------------------|
| In-memory `dict` repository | SQLite-backed `ApplicationRepository` |
| Pydantic `BaseModel` models | SQLModel models with `table=True` |
| No persistence across restarts | `data/applications.db` survives restarts |
| No schema history | Alembic migrations in `migrations/versions/` |
| `conftest.py` cleared an in-memory dict | `conftest.py` creates/destroys a temp SQLite DB per test |
