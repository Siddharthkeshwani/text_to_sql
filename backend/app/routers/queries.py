import asyncio
from time import monotonic
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response

from ..deps import CurrentUser, Db
from ..errors import AppError
from ..schemas.common import Page
from ..schemas.queries import ApproveIn, ExecutionOut, GenerateIn, QueryRunOut, RejectIn, Status
from ..services import query_runs
from ..services.query_pipeline import generate
from ..services.rate_limit import limit_execute, limit_generate

router = APIRouter(prefix="/queries")


@router.post("/generate", response_model=QueryRunOut, status_code=201)
async def generate_query(body: GenerateIn, request: Request, response: Response, user: CurrentUser, db: Db):
    started = monotonic()
    try:
        async with asyncio.timeout(5):
            remaining = await limit_generate(db, user.id)
    except TimeoutError:
        raise AppError("internal_error", "The rate limit could not be checked.", 503) from None
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return await generate(db, user, request.app.state.groq, body.question, started, round((monotonic() - started) * 1000))


@router.get("", response_model=Page[QueryRunOut])
async def list_queries(
    user: CurrentUser, db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    q: Annotated[str, Query(max_length=200)] = "",
    status: Status | None = None,
    sort: Literal["created_at", "status", "risk_level"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    scope: Literal["mine", "all"] = "mine",
):
    return await query_runs.list_runs(db, user, limit, offset, q, status, sort, order, scope)


@router.get("/{query_id}", response_model=QueryRunOut)
async def get_query(query_id: UUID, user: CurrentUser, db: Db):
    return await query_runs.get_run(db, user, query_id)


@router.post("/{query_id}/approve", response_model=QueryRunOut)
async def approve_query(query_id: UUID, body: ApproveIn, user: CurrentUser, db: Db):
    run = await query_runs.get_run(db, user, query_id)
    return await query_runs.approve(db, user, run, body)


@router.post("/{query_id}/reject", response_model=QueryRunOut)
async def reject_query(query_id: UUID, body: RejectIn, user: CurrentUser, db: Db):
    run = await query_runs.get_run(db, user, query_id)
    return await query_runs.reject(db, user, run, body)


@router.post("/{query_id}/execute", response_model=ExecutionOut)
async def execute_query(query_id: UUID, response: Response, user: CurrentUser, db: Db):
    run = await query_runs.get_run(db, user, query_id)
    query_runs.assert_state(run, query_runs.RUN_STATES)
    remaining = await limit_execute(db, user.id)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return await query_runs.execute(db, user, run)
