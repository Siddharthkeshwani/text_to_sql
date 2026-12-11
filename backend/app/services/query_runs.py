from datetime import datetime, timezone
from time import monotonic
from uuid import UUID

import httpx
from postgrest.exceptions import APIError

from ..config import COST_BLOCK, ROW_CAP, TIMEOUT_MS
from ..errors import AppError, log, request_id
from ..schemas.common import Page, Principal
from ..schemas.queries import Check, ExecutionOut, QueryRunOut, ValidationReport
from .rate_limit import audit
from .risk import score_risk
from .sql_guard import validate_sql

REVIEW_STATES = ("pending_review", "needs_admin_approval")
RUN_STATES = ("approved", "executed")


async def insert_run(db, user: Principal, values: dict) -> dict:
    response = await db.table("query_runs").insert({
        "user_id": str(user.id), "last_actor": str(user.id), "request_id": request_id.get(), **values,
    }).execute()
    return response.data[0]


async def get_run(db, user: Principal, query_id: UUID) -> dict:
    response = await db.table("query_runs").select("*").eq("id", str(query_id)).limit(1).execute()
    if not response.data:
        raise AppError("not_found", "This query could not be found.", 404)
    run = response.data[0]
    if user.role != "admin" and run["user_id"] != str(user.id):
        log("query_access_denied", query_id=str(query_id))
        raise AppError("forbidden", "You cannot access this query.", 403)
    return run


async def list_runs(db, user, limit, offset, q, status, sort, order, scope):
    query = db.table("query_runs").select("*", count="exact")
    if scope == "mine":
        query = query.eq("user_id", str(user.id))
    elif user.role != "admin":
        raise AppError("forbidden", "Only admins can see all users’ queries.", 403)
    if q.strip():
        value = q.strip().replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_").replace("*", r"\*")
        query = query.ilike("question", f"%{value}%")
    if status:
        query = query.eq("status", status)
    result = await query.order(sort, desc=order == "desc").order("id").range(offset, offset + limit - 1).execute()
    total = result.count or 0
    return Page[QueryRunOut](
        items=[QueryRunOut.model_validate(row) for row in result.data],
        total=total, offset=offset, limit=limit, has_more=offset + limit < total,
    )


def assert_state(run: dict, allowed: tuple[str, ...]) -> None:
    if run["status"] not in allowed:
        raise AppError("invalid_state", "This action is unavailable in the query’s current state.", 409)


async def update_run(db, user: Principal, run: dict, changes: dict) -> dict:
    response = await (
        db.table("query_runs").update({**changes, "last_actor": str(user.id), "request_id": request_id.get()})
        .eq("id", run["id"]).eq("revision", run["revision"]).eq("status", run["status"]).execute()
    )
    if not response.data:
        raise AppError("invalid_state", "This query changed. Reload it before trying again.", 409)
    return response.data[0]


async def check_cost(db, report: ValidationReport) -> None:
    try:
        response = await db.rpc("explain_readonly", {"p_sql": report.normalized_sql}).execute()
        report.total_cost = float(response.data["total_cost"])
        report.plan_rows = int(response.data["plan_rows"])
    except (APIError, httpx.TransportError, KeyError, ValueError, TypeError) as exc:
        code = getattr(exc, "code", None) or ""
        log("explain_failed", upstream_code=code)
        if code == "57014" or isinstance(exc, httpx.TimeoutException):
            raise AppError("query_timeout", "The query plan exceeded the time limit.", 504) from None
        if code[:2] in {"22", "42"}:
            raise AppError("sql_blocked", "PostgreSQL could not plan this SQL.", 422) from None
        raise AppError("execution_failed", "The query plan could not be checked.", 503) from None
    passed = report.total_cost <= COST_BLOCK
    report.checks.append(Check(
        name="plan_cost", passed=passed, severity="error",
        detail=f"Estimated cost {report.total_cost:g}, estimated rows {report.plan_rows:,}.",
    ))
    if not passed:
        report.ok = False
        report.error_codes.append("cost_too_high")
        raise AppError("cost_too_high", "The estimated cost is above the allowed limit.", 422)


async def approve(db, user, run, body):
    assert_state(run, REVIEW_STATES)
    if run["status"] == "needs_admin_approval" and user.role != "admin":
        raise AppError("forbidden", "An admin must review this query.", 403)
    edited = body.edited_sql is not None
    report = validate_sql(body.edited_sql if edited else run["final_sql"], normalized=not edited)
    if not report.ok:
        await audit(db, user.id, "sql_blocked", query_id=run["id"], errors=report.error_codes)
        raise AppError("sql_blocked", "The SQL did not pass validation. Check the tables, columns and functions.", 422)
    if not edited and run.get("validation"):
        previous_report = ValidationReport.model_validate(run["validation"])
        current_names = {check.name for check in report.checks}
        report.checks.extend(check for check in previous_report.checks
                             if check.severity == "warning" and check.name not in current_names)
    await check_cost(db, report)
    reviewer = (run.get("reviewer_verdict") or {}).get("verdict") if not edited else None
    level, reasons = score_risk(report, run["confidence"], run["model_used"], run["source"], reviewer)
    if not edited and run["risk_level"] == "high":
        level, reasons = "high", list(dict.fromkeys([*reasons, *run["risk_reasons"]]))
    escalated = level == "high" and user.role != "admin"
    return await update_run(db, user, run, {
        "status": "needs_admin_approval" if escalated else "approved",
        "final_sql": report.normalized_sql, "edited": run["edited"] or edited,
        "validation": report.model_dump(mode="json"), "risk_level": level, "risk_reasons": reasons,
        "reviewer_verdict": None if edited else run.get("reviewer_verdict"),
        "approved_by": None if escalated else str(user.id),
        "approved_at": None if escalated else datetime.now(timezone.utc).isoformat(),
        "review_note": body.note,
    })


async def reject(db, user, run, body):
    assert_state(run, REVIEW_STATES)
    return await update_run(db, user, run, {"status": "rejected", "review_note": body.note})


def _cell(value):
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, list):
        return [_cell(item) for item in value]
    if isinstance(value, dict):
        return {key: _cell(item) for key, item in value.items()}
    return value


async def execute(db, user, run):
    assert_state(run, RUN_STATES)
    try:
        report = validate_sql(run["final_sql"], normalized=True)
        if not report.ok:
            raise AppError("sql_blocked", "The approved SQL no longer passes validation.", 422)
        await check_cost(db, report)
        risk, _ = score_risk(report)
        if risk == "high" and run["risk_level"] != "high":
            raise AppError("invalid_state", "The query risk increased. Generate a fresh query for admin review.", 409)
        started = monotonic()
        try:
            result = await db.rpc("run_readonly_query", {
                "p_sql": report.normalized_sql, "p_max_rows": ROW_CAP, "p_timeout_ms": TIMEOUT_MS,
            }).execute()
        except (APIError, httpx.TransportError) as exc:
            code = getattr(exc, "code", None)
            log("sandbox_failed", upstream_code=code)
            if code == "57014" or isinstance(exc, httpx.TimeoutException):
                raise AppError("query_timeout", "The query exceeded the three-second time limit.", 504) from None
            raise AppError("execution_failed", "The approved query could not run.", 422) from None
        elapsed = round((monotonic() - started) * 1000)
    except AppError as exc:
        if run["status"] == "approved":
            await update_run(db, user, run, {"status": "failed", "error_code": exc.code})
        else:
            await audit(db, user.id, "execution_failed", query_id=run["id"], code=exc.code)
        raise
    rows = [{key: _cell(value) for key, value in row.items()} for row in result.data["rows"]]
    await update_run(db, user, run, {
        "status": "executed", "row_count": len(rows), "exec_ms": elapsed, "error_code": None,
    })
    return ExecutionOut(
        columns=report.output_columns, rows=rows, row_count=len(rows),
        truncated=result.data["truncated"], exec_ms=elapsed,
    )
