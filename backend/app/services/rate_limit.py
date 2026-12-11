from ..config import LLM_DAILY_BUDGET
from ..errors import AppError, request_id


async def audit(db, user_id, event: str, **detail) -> None:
    await db.table("audit_log").insert({
        "user_id": str(user_id) if user_id else None,
        "event": event, "detail": detail, "request_id": request_id.get(),
    }).execute()


async def hit(db, user_id, key: str, window: int, maximum: int, code: str = "rate_limited") -> int:
    result = await db.rpc("rate_limit_hit", {"p_key": key, "p_window_seconds": window, "p_max": maximum}).execute()
    state = result.data[0]
    if not state["allowed"]:
        await audit(db, user_id, "rate_limited", limit=key.rsplit(":", 1)[-1], code=code)
        raise AppError(
            code, "The daily AI budget has been reached." if code == "budget_exhausted"
            else "Too many requests. Try again after the rate limit resets.",
            429, {"Retry-After": str(state["retry_after_seconds"]), "X-RateLimit-Remaining": "0"},
        )
    return state["remaining"]


async def limit_generate(db, user_id) -> int:
    minute = await hit(db, user_id, f"generate:{user_id}:minute", 60, 10)
    day = await hit(db, user_id, f"generate:{user_id}:day", 86400, 100)
    return min(minute, day)


async def limit_execute(db, user_id) -> int:
    return await hit(db, user_id, f"execute:{user_id}:minute", 60, 20)


async def spend_llm_call(db, user_id) -> int:
    return await hit(db, user_id, "llm:global:day", 86400, LLM_DAILY_BUDGET, "budget_exhausted")
