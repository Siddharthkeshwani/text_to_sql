import asyncio
from time import monotonic

from ..config import EXAMPLE_THRESHOLD, MODELS, PIPELINE_SECONDS
from ..errors import AppError, log
from ..schemas.queries import Attempt, GeneratedSQL, PipelineStep
from .input_guard import guard_input
from .prompts import generation_messages
from .query_runs import check_cost, insert_run
from .rate_limit import audit, spend_llm_call
from .reviewer import review_sql
from .risk import score_risk
from .schema_retriever import match_contact_lookup, retriever, token_score, words
from .sql_guard import validate_sql

REPAIRABLE = {"unknown_column", "unknown_table", "table_declaration_mismatch"}
BLOCKED_MESSAGE = "This question or SQL could not be approved. Ask a business question about ShopSphere."


def match_example(question: str, context):
    tokens = words(question)
    for score, example in context.examples:
        expected = words(example["question"])
        if score >= EXAMPLE_THRESHOLD and len(tokens) == len(expected) and all(
            a == b or (a.isalpha() and b.isalpha() and token_score(a, b) >= .8)
            for a, b in zip(tokens, expected)
        ):
            return example
    return None


async def generate(db, user, client, question: str, started: float, rate_ms: int):
    deadline = started + PIPELINE_SECONDS
    chain: list[Attempt] = []
    steps = [PipelineStep(step="rate_limit", ok=True, ms=rate_ms, detail="Per-user limit checked.")]
    values: dict = {"question": question, "status": "blocked"}
    pending_error: AppError | None = None

    def step(name: str, when: float, ok: bool, detail: str) -> None:
        steps.append(PipelineStep(step=name, ok=ok, ms=round((monotonic() - when) * 1000), detail=detail))

    async def process():
        when = monotonic()
        decision = guard_input(question)
        values["question"] = decision.text[:500]
        step("input_guard", when, decision.code is None, "Question checked." if not decision.code else BLOCKED_MESSAGE)
        if decision.code:
            values.update(block_code=decision.code, explanation=BLOCKED_MESSAGE)
            log("question_blocked", reason=decision.reason, code=decision.code)
            return

        when = monotonic()
        context = retriever.retrieve(decision.text)
        step("schema_retrieval", when, True, f"Retrieved {len(context.tables)} catalog tables.")

        async def budget():
            await spend_llm_call(db, user.id)

        when = monotonic()
        output = None
        model_index = -1
        model = None
        source = "llm"
        generation_deadline = deadline - 5
        contact_example = match_contact_lookup(decision.text)
        if contact_example is None:
            messages = generation_messages(decision.text, context)
            for index, candidate in enumerate(MODELS):
                output = await client.attempt(candidate, messages, GeneratedSQL, generation_deadline, budget, chain)
                if output is not None:
                    model, model_index = candidate, index
                    break
        if output is None:
            example = contact_example or match_example(decision.text, context)
            if example is None:
                step("llm_generation", when, False, "The generation models were unavailable.")
                raise AppError("llm_unavailable", "SQL generation is temporarily unavailable. Try again.", 503)
            source = "example_library"
            output = GeneratedSQL(
                refused=False, refusal_reason=None, sql=example["sql"], explanation=example["explanation"],
                tables_used=[], assumptions=[], confidence=.85,
            )
        step("llm_generation", when, not output.refused,
             "The model refused this question." if output.refused else model or "Example library")
        values.update(
            model_used=model, source=source, confidence=output.confidence,
            generated_sql=output.sql, explanation=output.explanation,
        )
        if output.refused:
            values.update(block_code="llm_refused", explanation=BLOCKED_MESSAGE, generated_sql=None)
            return

        when = monotonic()
        report = validate_sql(output.sql, output.tables_used if source == "llm" else None)
        if not report.ok and set(report.error_codes) <= REPAIRABLE and source == "llm" and model_index + 1 < len(MODELS):
            repair_started = monotonic()
            repair_model = MODELS[model_index + 1]
            repaired = await client.attempt(
                repair_model,
                generation_messages("", context, {"sql": output.sql, "codes": report.error_codes}),
                GeneratedSQL, generation_deadline, budget, chain,
            )
            if repaired is not None and not repaired.refused:
                output, model = repaired, repair_model
                report = validate_sql(output.sql, output.tables_used)
                values.update(model_used=model, confidence=output.confidence, explanation=output.explanation)
            step("sql_repair", repair_started, report.ok, "One repair attempt checked against the catalog.")
        step("sql_validation", when, report.ok, "SQL validated." if report.ok else "SQL failed static validation.")
        values["validation"] = report.model_dump(mode="json")
        if not report.ok:
            values.update(block_code="sql_blocked", explanation=BLOCKED_MESSAGE)
            return

        when = monotonic()
        try:
            await check_cost(db, report)
        except AppError as exc:
            step("cost_check", when, False, exc.message)
            values["validation"] = report.model_dump(mode="json")
            if exc.code in {"cost_too_high", "sql_blocked"}:
                values.update(block_code=exc.code, explanation=exc.message)
                return
            raise
        values["validation"] = report.model_dump(mode="json")
        step("cost_check", when, True, f"Estimated plan cost {report.total_cost:g}.")

        when = monotonic()
        reviewer = await review_sql(client, decision.text, report.normalized_sql, context, model, budget, deadline - 2)
        step("ai_review", when, reviewer is not None, f"Reviewer verdict: {reviewer.verdict}."
             if reviewer else "AI reviewer unavailable. Deterministic checks completed.")
        level, reasons = score_risk(report, output.confidence, model, source, reviewer.verdict if reviewer else None)
        values.update(
            final_sql=report.normalized_sql, risk_level=level, risk_reasons=reasons,
            reviewer_verdict=reviewer.model_dump(mode="json") if reviewer else None,
            status="needs_admin_approval" if level == "high" else "pending_review",
        )

    try:
        async with asyncio.timeout(deadline - monotonic() - 1.5):
            await process()
    except TimeoutError:
        pending_error = AppError("llm_unavailable", "The review took too long. Try again.", 503)
    except AppError as exc:
        pending_error = exc
    if pending_error:
        values.update(status="blocked", block_code=pending_error.code, explanation=pending_error.message)
    serialized = [attempt.model_dump(mode="json") for attempt in chain]
    try:
        async with asyncio.timeout(deadline - monotonic()):
            if len(chain) > 1 or values.get("source") == "example_library":
                event = "llm_fallback" if chain else "contact_example_selected"
                await audit(db, user.id, event, attempts=serialized, source=values.get("source", "llm"))
            row = await insert_run(db, user, {
                **values, "fallback_chain": serialized,
                "pipeline": [value.model_dump(mode="json") for value in steps],
            })
    except TimeoutError:
        raise AppError("llm_unavailable", "The review took too long. Try again.", 503) from None
    if pending_error:
        raise pending_error
    return row
