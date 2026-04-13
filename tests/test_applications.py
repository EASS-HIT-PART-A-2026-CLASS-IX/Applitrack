"""
Test suite for the Job Application Tracker API.

Every test receives a fresh, isolated SQLite database via the 'client' fixture
defined in conftest.py — no shared state between tests.
"""

from datetime import date, timedelta


# ── helpers ───────────────────────────────────────────────────────────────────

def _today() -> str:
    return date.today().isoformat()


def _past(days: int = 7) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _future(days: int = 1) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def _post_application(client, **overrides):
    """POST one application and return the response."""
    payload = {
        "company": "Acme Corp",
        "position": "Backend Engineer",
        "status": "applied",
        "applied_date": _today(),
        **overrides,
    }
    return client.post("/applications", json=payload)


# ── health ────────────────────────────────────────────────────────────────────

def test_health_returns_ok(client):
    """Health endpoint returns 200 with status and app name."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "Job Application Tracker" in data["app"]


# ── list ──────────────────────────────────────────────────────────────────────

def test_list_applications_empty_initially(client):
    """Empty database returns an empty array."""
    response = client.get("/applications")
    assert response.status_code == 200
    assert response.json() == []


def test_list_applications_returns_all_created(client):
    """All created applications appear in the list."""
    _post_application(client)
    _post_application(client, company="Meta")
    response = client.get("/applications")
    assert response.status_code == 200
    assert len(response.json()) == 2


# ── create ────────────────────────────────────────────────────────────────────

def test_create_application_returns_201_with_payload(client):
    """Creating an application returns 201 with the persisted payload."""
    response = _post_application(client)
    assert response.status_code == 201
    data = response.json()
    assert data["company"] == "Acme Corp"
    assert data["position"] == "Backend Engineer"
    assert data["status"] == "applied"
    assert data["id"] == 1


def test_create_application_strips_whitespace(client):
    """Leading/trailing whitespace is normalised on company and position."""
    response = _post_application(client, company="  Google  ", position="  SWE II  ")
    assert response.status_code == 201
    data = response.json()
    assert data["company"] == "Google"
    assert data["position"] == "SWE II"


def test_application_ids_are_sequential(client):
    """Repository assigns sequential integer IDs."""
    first_id = _post_application(client).json()["id"]
    second_id = _post_application(client, company="Meta").json()["id"]
    assert second_id == first_id + 1


def test_create_application_default_status_is_applied(client):
    """When status is omitted, it defaults to 'applied'."""
    payload = {"company": "Startup", "position": "Founding Engineer", "applied_date": _today()}
    response = client.post("/applications", json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "applied"


def test_create_application_with_notes(client):
    """Optional notes field is persisted and returned."""
    response = _post_application(client, notes="Referred by Jane Doe")
    assert response.status_code == 201
    assert response.json()["notes"] == "Referred by Jane Doe"


def test_create_application_persists_across_requests(client):
    """Data written in one request is readable in a subsequent one."""
    _post_application(client, company="Stripe", position="Infra Engineer")
    data = client.get("/applications").json()
    assert len(data) == 1
    assert data[0]["company"] == "Stripe"


# ── create — validation failures ─────────────────────────────────────────────

def test_create_rejects_future_applied_date(client):
    """applied_date in the future is rejected with 422."""
    response = _post_application(client, applied_date=_future())
    assert response.status_code == 422


def test_create_rejects_missing_company(client):
    """Missing required field 'company' returns 422."""
    payload = {"position": "Engineer", "applied_date": _today()}
    assert client.post("/applications", json=payload).status_code == 422


def test_create_rejects_missing_position(client):
    """Missing required field 'position' returns 422."""
    payload = {"company": "Acme", "applied_date": _today()}
    assert client.post("/applications", json=payload).status_code == 422


def test_create_rejects_missing_applied_date(client):
    """Missing required field 'applied_date' returns 422."""
    payload = {"company": "Acme", "position": "Engineer"}
    assert client.post("/applications", json=payload).status_code == 422


def test_create_rejects_invalid_status(client):
    """An unrecognised status value returns 422."""
    assert _post_application(client, status="ghosted").status_code == 422


def test_create_rejects_empty_company(client):
    """Empty string for company fails min_length validation."""
    assert _post_application(client, company="").status_code == 422


# ── read ──────────────────────────────────────────────────────────────────────

def test_read_application_by_id(client):
    """GET /applications/{id} returns the correct record."""
    created_id = _post_application(client).json()["id"]
    response = client.get(f"/applications/{created_id}")
    assert response.status_code == 200
    assert response.json()["id"] == created_id
    assert response.json()["company"] == "Acme Corp"


def test_read_missing_application_returns_404(client):
    """Requesting a non-existent ID returns 404."""
    response = client.get("/applications/9999")
    assert response.status_code == 404
    assert "9999" in response.json()["detail"]


# ── update (PATCH) ────────────────────────────────────────────────────────────

def test_patch_advances_status(client):
    """PATCH can advance the status to a later stage."""
    created_id = _post_application(client).json()["id"]
    response = client.patch(f"/applications/{created_id}", json={"status": "interview"})
    assert response.status_code == 200
    assert response.json()["status"] == "interview"
    assert response.json()["company"] == "Acme Corp"  # other fields unchanged


def test_patch_sets_notes(client):
    """PATCH can add or update the notes field."""
    created_id = _post_application(client).json()["id"]
    response = client.patch(f"/applications/{created_id}", json={"notes": "Great phone screen!"})
    assert response.status_code == 200
    assert response.json()["notes"] == "Great phone screen!"


def test_patch_missing_application_returns_404(client):
    """PATCHing a non-existent ID returns 404."""
    assert client.patch("/applications/9999", json={"status": "offer"}).status_code == 404


def test_patch_persists_to_database(client):
    """An update is visible on subsequent GET requests."""
    created_id = _post_application(client).json()["id"]
    client.patch(f"/applications/{created_id}", json={"status": "offer"})
    assert client.get(f"/applications/{created_id}").json()["status"] == "offer"


# ── delete ────────────────────────────────────────────────────────────────────

def test_delete_application(client):
    """DELETE returns 204 and the record is no longer retrievable."""
    created_id = _post_application(client).json()["id"]
    assert client.delete(f"/applications/{created_id}").status_code == 204
    assert client.get(f"/applications/{created_id}").status_code == 404


def test_delete_missing_application_returns_404(client):
    """Deleting a non-existent ID returns 404."""
    assert client.delete("/applications/9999").status_code == 404


def test_delete_removes_only_target(client):
    """Deleting one record leaves the other intact."""
    id1 = _post_application(client, company="A").json()["id"]
    id2 = _post_application(client, company="B").json()["id"]
    client.delete(f"/applications/{id1}")
    remaining = client.get("/applications").json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == id2
