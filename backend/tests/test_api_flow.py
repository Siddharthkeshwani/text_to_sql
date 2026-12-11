import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from supabase import acreate_client
from supabase.lib.client_options import AsyncClientOptions

from app import main
from app.config import MODELS, Settings
from app.services.llm_client import GroqClient

ANALYST = "00000000-0000-4000-8000-000000000011"
ADMIN = "00000000-0000-4000-8000-000000000012"
OTHER = "00000000-0000-4000-8000-000000000013"
DATE = datetime.now(timezone.utc).isoformat()
TRUSTED_SQL = "select count(*) as delivered_orders from orders where status = 'delivered'"
TOKEN = {ANALYST: "analyst-token", ADMIN: "admin-token", OTHER: "other-token"}


class Fixture:
    def __init__(self):
        self.db_rows = {}
        self.audits = []
        self.llm_cases = []
        self.model_calls = []
        self.limit = None
        self.analysis_config = {"total_cost": 22, "plan_rows": 1}
        self.executions = 0

    def supabase(self, request: httpx.Request):
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        if path.endswith("/auth/v1/user"):
            token = request.headers.get("Authorization", "").removeprefix("Bearer ")
            user = next((user for user, value in TOKEN.items() if value == token), None)
            if not user:
                return httpx.Response(401, json={"code": "bad_jwt", "msg": "Invalid token"})
            return httpx.Response(200, json={"id": user, "aud": "authenticated", "created_at": DATE, "app_metadata": {}, "user_metadata": {}})
        if path.endswith("/auth/v1/token"):
            return httpx.Response(200, json={"access_token": TOKEN[ANALYST]})
        if path.endswith("/profiles"):
            user = request.url.params["id"].removeprefix("eq.")
            role = "admin" if user == ADMIN else "analyst"
            return httpx.Response(200, json=[{"id": user, "email": role + "@example.test", "role": role}])
        if path.endswith("/rate_limit_hit"):
            allowed = self.limit != body["p_key"]
            return httpx.Response(200, json=[{"allowed": allowed, "remaining": 8, "retry_after_seconds": 12}])
        if path.endswith("/explain_readonly"):
            assert body["p_sql"].upper().startswith(("SELECT", "WITH"))
            return httpx.Response(200, json=self.analysis_config)
        if path.endswith("/demo_table_count"):
            return httpx.Response(200, json=6)
        if path.endswith("/run_readonly_query"):
            if body["p_sql"] == "SELECT 1 AS probe":
                return httpx.Response(200, json={"rows": [{"probe": 1}], "truncated": False})
            self.executions += 1
            assert body["p_max_rows"] == 200 and body["p_timeout_ms"] == 3000
            return httpx.Response(200, json={"rows": [{"delivered_orders": 2118}], "truncated": False})
        if path.endswith("/audit_log"):
            self.audits.append(body)
            return httpx.Response(201, json=[body])
        if path.endswith("/query_runs"):
            if request.method == "POST":
                run = {"id": str(uuid4()), "revision": 0, "created_at": DATE, "updated_at": DATE,
                       "edited": False, **body}
                self.db_rows[run["id"]] = run
                return httpx.Response(201, json=[run])
            params = request.url.params
            rows = [run for run in self.db_rows.values() if all(
                key not in params or str(run.get(key)) == params[key].removeprefix("eq.")
                for key in ("id", "user_id", "status", "revision")
            )]
            if request.method == "PATCH":
                for run in rows:
                    run.update(body, revision=run["revision"] + 1)
            return httpx.Response(200, json=rows, headers={"Content-Range": f"0-{max(0, len(rows)-1)}/{len(rows)}"})
        raise AssertionError(f"Unsupported fixture endpoint {request.method} {path}")

    def groq(self, request: httpx.Request):
        payload = json.loads(request.content)
        self.model_calls.append(payload["model"])
        system = payload["messages"][0]["content"]
        if system.startswith("Review"):
            content = {"verdict": "ok", "issues": []}
        else:
            outcome = self.llm_cases.pop(0) if self.llm_cases else TRUSTED_SQL
            if isinstance(outcome, int):
                return httpx.Response(outcome, json={"error": {"message": "fixture"}})
            content = outcome if isinstance(outcome, dict) else {
                "refused": False, "refusal_reason": None, "sql": outcome, "explanation": "Counts delivered orders.",
                "tables_used": ["customers"] if "customers" in outcome else ["orders"],
                "assumptions": [], "confidence": .96,
            }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content)}}]})


@pytest.fixture
def fixture_app(monkeypatch):
    fixture = Fixture()
    settings = Settings(
        supabase_url="https://fixture.example", supabase_anon_key="fixture.public.signature",
        supabase_service_role_key="fixture.private.signature", groq_api_key="gsk_" + "X" * 30,
        _env_file=None,
    )

    async def clients(settings):
        transport = httpx.MockTransport(fixture.supabase)
        return tuple([
            await acreate_client(settings.supabase_url, key, AsyncClientOptions(
                httpx_client=httpx.AsyncClient(transport=transport),
                persist_session=False, auto_refresh_token=False, postgrest_client_retry=False,
            ))
            for key in [settings.supabase_anon_key, settings.supabase_service_role_key]
        ])

    class TestGroq(GroqClient):
        def __init__(self, http, key):
            http._transport = httpx.MockTransport(fixture.groq)
            super().__init__(http, key)

    monkeypatch.setattr(main, "make_clients", clients)
    monkeypatch.setattr(main, "GroqClient", TestGroq)
    with TestClient(main.create_app("test", settings)) as app:
        yield fixture, app


def headers(user=ANALYST):
    return {"Authorization": "Bearer " + TOKEN[user]}


def ask(api, question="How many orders were delivered?"):
    return api.post("/api/queries/generate", headers=headers(), json={"question": question})


def test_local_smoke_journey(fixture_app):
    fixture, api = fixture_app
    fixture.llm_cases = [429, TRUSTED_SQL]
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "smoke_test.py"
    spec = importlib.util.spec_from_file_location("askdb_smoke", script_path)
    smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)

    def call(request):
        if request.url.host == "fixture.example":
            return fixture.supabase(request)
        response = api.request(request.method, request.url.raw_path.decode(), headers=request.headers, content=request.content)
        return httpx.Response(response.status_code, content=response.content, headers=response.headers)

    with httpx.Client(transport=httpx.MockTransport(call)) as local:
        assert smoke.run(local, "http://localhost:8000", "https://fixture.example",
                         "fixture.public.signature", "analyst@example.test", "fixture", pause=lambda _: None)
    executed = next(run for run in fixture.db_rows.values() if run["status"] == "executed")
    assert executed["row_count"] == 1 and "rows" not in executed
    assert [attempt["outcome"] for attempt in executed["fallback_chain"]] == ["http_429", "ok"]
    assert fixture.executions == 1
    assert any(event["event"] == "llm_fallback" for event in fixture.audits)


def test_escalation_and_access(fixture_app):
    fixture, api = fixture_app
    response = ask(api)
    assert response.status_code == 201, response.text
    path = "/api/queries/" + response.json()["id"]
    assert api.get(path).json()["error"]["code"] == "missing_token"
    assert api.get(path, headers=headers(OTHER)).status_code == 404
    edited = api.post(path + "/approve", headers=headers(), json={
        "edited_sql": "SELECT phone FROM demo.customers LIMIT 5",
    })
    assert edited.status_code == 200, edited.text
    assert edited.json()["status"] == "needs_admin_approval"
    assert api.post(path + "/approve", headers=headers(), json={}).status_code == 403
    assert api.post(path + "/execute", headers=headers()).status_code == 409
    queue = api.get("/api/queries?scope=all&status=needs_admin_approval", headers=headers(ADMIN))
    assert queue.json()["total"] == 1
    approved = api.post(path + "/approve", headers=headers(ADMIN), json={"note": "Reviewed"})
    assert approved.json()["status"] == "approved"
    assert approved.json()["review_note"] == "Reviewed"
    assert fixture.executions == 0


def test_repair_and_rate_limit(fixture_app):
    fixture, api = fixture_app
    fixture.llm_cases = ["select misspelled_column from orders", TRUSTED_SQL]
    response = ask(api)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["status"] == "pending_review"
    assert result["model_used"] == MODELS[1]
    assert any(step["step"] == "sql_repair" and step["ok"] for step in result["pipeline"])
    fixture.limit = "llm:global:day"
    denied = ask(api)
    assert denied.status_code == 429
    assert denied.json()["error"]["code"] == "budget_exhausted"
    assert denied.headers["retry-after"] == "12"
    assert denied.headers["x-ratelimit-remaining"] == "0"


def test_header_and_validation_envelopes(fixture_app):
    _, api = fixture_app
    request = api.get("/api/health", headers={"X-Request-ID": "fixture-req"})
    assert request.headers["X-Request-ID"] == "fixture-req"
    assert request.headers["Cache-Control"] == "no-store"
    assert api.get("/api/unknown").json()["error"]["code"] == "not_found"
    assert api.post("/api/health").json()["error"]["code"] == "method_not_allowed"
    assert api.post("/api/queries/generate", headers=headers(), json={"question": "x"}).status_code == 422
    assert api.post("/api/queries/generate", headers=headers(), content=b"x" * 65537).status_code == 413


def test_example_fallback_and_cost_block(fixture_app):
    fixture, api = fixture_app
    fixture.llm_cases = [503, 503, 503]
    fallback = ask(api).json()
    assert fallback["status"] == "pending_review"
    assert fallback["risk_level"] == "medium"
    assert fallback["source"] == "example_library"
    assert len(fallback["fallback_chain"]) == 3
    fixture.analysis_config = {"total_cost": 500_001, "plan_rows": 1}
    expensive = ask(api).json()
    assert expensive["status"] == "blocked"
    assert expensive["block_code"] == "cost_too_high"
    assert "cost_too_high" in expensive["validation"]["error_codes"]
    assert fixture.executions == 0


@pytest.mark.parametrize(("question", "column", "limit"), [
    ("List the first five customer email addresses", "customers.email", 5),
    ("Show customer phone numbers", "customers.phone", 10),
    ("List the first 5 customer email addresses", "customers.email", 5),
    ("Show customer emails", "customers.email", 10),
])
def test_contact_lookup_requires_admin_review(fixture_app, question, column, limit):
    fixture, api = fixture_app
    fixture.llm_cases = [503]
    response = ask(api, question)
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["status"] == "needs_admin_approval"
    assert run["risk_level"] == "high"
    assert run["source"] == "example_library"
    assert run["validation"]["sensitive_columns"] == [column]
    assert f"LIMIT {limit}" in run["final_sql"]
    assert fixture.llm_cases == [503]
    assert any(event["event"] == "contact_example_selected" for event in fixture.audits)

    path = "/api/queries/" + run["id"]
    assert api.post(path + "/approve", headers=headers(), json={}).status_code == 403
    assert api.post(path + "/execute", headers=headers()).status_code == 409
    assert fixture.executions == 0


@pytest.mark.parametrize("question", [
    "When did Beethoven write his ninth symphony?",
    "Show customer phone numbers in Canada",
    "Show customer email addresses only if both contact fields are present",
])
def test_model_refusal_is_persisted(fixture_app, question):
    fixture, api = fixture_app
    fixture.llm_cases = [{
        "refused": True, "refusal_reason": "Out of scope", "sql": None, "explanation": "",
        "tables_used": [], "assumptions": [], "confidence": 1,
    }]
    refusal = ask(api, question).json()
    assert refusal["status"] == "blocked" and refusal["block_code"] == "llm_refused"
    assert fixture.db_rows[refusal["id"]]["status"] == "blocked"
    assert fixture.executions == 0
