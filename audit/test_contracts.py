"""Local fixture-based authorization and validation contracts."""
from uuid import UUID

import pytest

from backend.tests.test_api_flow import ADMIN, ANALYST, OTHER, fixture_app, headers

PUBLIC = ("/api/health", "/api/health/config", "/api/health/db")
AUTH_GETS = ("/api/me", "/api/schema", "/api/schema/search", "/api/queries")


@pytest.mark.parametrize("path", PUBLIC)
def test_public_health_is_noncacheable(fixture_app, path):
    _, api = fixture_app
    response = api.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-request-id"]


@pytest.mark.parametrize("path", AUTH_GETS)
@pytest.mark.parametrize(("role", "expected"), [(None, 401), (ANALYST, 200), (OTHER, 200), (ADMIN, 200)])
def test_workspace_reads_require_a_profile(fixture_app, path, role, expected):
    _, api = fixture_app
    response = api.get(path, headers=headers(role) if role else {})
    assert response.status_code == expected
    assert response.headers["cache-control"] == "no-store"


def create_run(api):
    response = api.post("/api/queries/generate", headers=headers(ANALYST), json={"question": "audit_count delivered orders"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.parametrize(("role", "expected"), [(None, 401), (ANALYST, 200), (OTHER, 404), (ADMIN, 200)])
def test_query_visibility(fixture_app, role, expected):
    _, api = fixture_app
    run = create_run(api)
    path = f"/api/queries/{run}"
    credentials = headers(role) if role else {}
    response = api.get(path, headers=credentials)
    assert response.status_code == expected
    if role == OTHER:
        missing = api.get(f"/api/queries/{UUID(int=1)}", headers=credentials)
        assert (response.status_code, response.json()) == (missing.status_code, missing.json())


@pytest.mark.parametrize("action", ["approve", "reject", "execute"])
@pytest.mark.parametrize(("role", "expected"), [(None, 401), (OTHER, 404)])
def test_other_actors_cannot_change_run(fixture_app, action, role, expected):
    fixture, api = fixture_app
    run = create_run(api)
    response = api.post(f"/api/queries/{run}/{action}", headers=headers(role) if role else {}, json={})
    assert response.status_code == expected
    assert fixture.db_rows[run]["status"] == "pending_review"
    assert fixture.executions == 0


@pytest.mark.parametrize(("role", "expected"), [(None, 401), (ANALYST, 403), (OTHER, 403), (ADMIN, 200)])
def test_global_queue_requires_admin(fixture_app, role, expected):
    _, api = fixture_app
    assert api.get("/api/queries", params={"scope": "all"}, headers=headers(role) if role else {}).status_code == expected


@pytest.mark.parametrize("path", ["/api/queries", "/api/schema/search"])
@pytest.mark.parametrize("params", [{"limit": 101}, {"limit": 0}, {"offset": -1}, {"offset": 1_000_001}])
def test_pagination_bounds(fixture_app, path, params):
    _, api = fixture_app
    assert api.get(path, params=params, headers=headers()).status_code == 422


def test_payload_rejects_unsupported_fields(fixture_app):
    fixture, api = fixture_app
    response = api.post("/api/queries/generate", headers=headers(), json={
        "question": "audit_count orders", "display_label": "unsupported",
    })
    assert response.status_code == 422
    assert not fixture.db_rows


def test_approval_rejects_unsupported_fields(fixture_app):
    fixture, api = fixture_app
    run = create_run(api)
    response = api.post(f"/api/queries/{run}/approve", headers=headers(ANALYST), json={
        "note": "audit_fixture", "display_label": "unsupported",
    })
    assert response.status_code == 422
    assert fixture.db_rows[run]["status"] == "pending_review"
