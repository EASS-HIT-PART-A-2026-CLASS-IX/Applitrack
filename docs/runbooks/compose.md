# Compose Runbook

Everything that graders need to launch, verify, and test the EX3 stack.

## Prerequisites

- Docker Desktop running (Engine ≥ 24)
- `uv` installed (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Port 8000 and 6379 free

---

## 1. Launch the stack

```bash
cd "Engineering of Advanced Software Solutions/Project"

# Copy env template if you haven't already
cp .env.example .env

# Build images and start all three services
docker compose up --build
```

Expected output — all three services should report `healthy`:

```
✔ Container project-redis-1   Healthy
✔ Container project-api-1     Healthy
✔ Container project-worker-1  Started
```

To run in the background:

```bash
docker compose up --build -d
docker compose ps          # confirm services are healthy
docker compose logs -f api # tail API logs
```

---

## 2. Verify health and rate-limit headers

### Health check

```bash
curl http://localhost:8000/health
# {"status":"ok","app":"Job Application Tracker"}
```

### Rate-limit headers

Make any request and inspect the headers:

```bash
curl -i http://localhost:8000/applications
```

Look for (added when Redis is active):

```
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 59
```

### Redis key inspection

```bash
docker exec -it project-redis-1 redis-cli KEYS "*"
```

---

## 3. JWT authentication smoke test

```bash
# Obtain admin token
TOKEN=$(curl -s -X POST http://localhost:8000/token \
  -d "username=admin&password=secret" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Call JWT-protected admin stats
curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/admin/stats

# Confirm unauthenticated request is rejected (expect 401)
curl -i http://localhost:8000/admin/stats
```

---

## 4. Run the async refresh worker manually

The Arq worker runs automatically inside the `worker` container on a schedule.
To trigger the refresh script manually (outside Docker):

```bash
# API must be running first
uv run python scripts/refresh.py run --stale-days 0   # refresh everything
```

---

## 5. Generate the weekly digest (enhancement)

```bash
uv run python scripts/digest.py              # writes docs/digest.md
uv run python scripts/digest.py --stdout     # print to terminal
```

---

## 6. Run pytest locally (with Redis optional)

```bash
# Install dependencies
uv sync

# Apply database migrations
uv run alembic upgrade head

# Run the full test suite
uv run pytest tests -v

# Run only EX3-specific tests
uv run pytest tests/test_security.py tests/test_refresh.py tests/test_digest.py -v
```

### CI note

In GitHub Actions, add a `services.redis` block so the async refresh tests
have Redis available:

```yaml
services:
  redis:
    image: redis:7-alpine
    ports:
      - 6379:6379
```

---

## 7. Stop the stack

```bash
docker compose down          # stops + removes containers
docker compose down -v       # also removes the named volume (clears DB)
```

---

## 8. Troubleshooting

| Symptom | Fix |
|---------|-----|
| `api` container unhealthy | Check `docker compose logs api`; migrations may be slow on first run — increase `start_period` |
| Redis connection refused (local) | Start Redis: `docker run --rm -p 6379:6379 redis:7-alpine` |
| Worker exits immediately | Ensure `api` is healthy first; check `docker compose logs worker` |
| 401 on `/admin/stats` | Token expired (30 min TTL) — re-run the token request above |
| Port 8000 in use | Stop any local uvicorn: `lsof -ti:8000 \| xargs kill` |
