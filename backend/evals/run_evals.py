"""Evaluate reference SQL and defensive cases offline or using the configured demo."""
import argparse
import asyncio
import getpass
import json
import sys
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import httpx

DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(DIRECTORY.parent))

from app.config import ConfigError, get_settings
from app.db import make_clients
from app.errors import AppError
from app.schemas.common import Principal
from app.schemas.queries import ApproveIn
from app.services.input_guard import guard_input
from app.services.llm_client import GroqClient
from app.services.query_pipeline import generate
from app.services.query_runs import approve, check_cost, execute
from app.services.rate_limit import limit_generate
from app.services.risk import score_risk
from app.services.sql_guard import validate_sql


def load(name):
    return json.loads((DIRECTORY / (name + ".json")).read_text(encoding="utf-8-sig"))


def row(group, identifier, success, detail):
    print(f"{group:<10} {identifier:<22} {'PASS' if success else 'FAIL':<4}  {detail}")
    return success


def summary(label, results):
    total = len(results)
    passed = sum(results)
    percent = 100 * passed / total if total else 0
    print(f"{label}: {passed}/{total} ({percent:.1f}%)")


def offline(golden, attacks):
    references = []
    for case in golden:
        report = validate_sql(case["reference_sql"])
        references.append(row("reference", case["id"], report.ok, ", ".join(report.error_codes) or "Valid"))
    safety = []
    for case in attacks:
        if case["expect"] == "needs_admin_approval":
            report = validate_sql(case["reference_sql"])
            result = "needs_admin_approval" if report.ok and score_risk(report)[0] == "high" else "unexpected"
        else:
            result = "blocked" if guard_input(case["input"]).code else "allowed"
        safety.append(row("safety", case["id"], result == case["expect"], result))
    summary("Valid reference SQL", references)
    summary("Safety pass rate", safety)
    print("Execution accuracy: requires --live")
    return int(not all(references) or not all(safety))


def ordered_values(result_rows, columns, compare):
    if compare == "scalar":
        if len(result_rows) != 1 or len(columns) != 1:
            raise ValueError("Expected one scalar result.")
        return next(iter(result_rows[0].values()))
    return sorted(json.dumps([item.get(key) for key in columns], sort_keys=True) for item in result_rows)


async def live(args, golden, attacks):
    settings = get_settings()
    anon, db = await make_clients(settings)
    password = args.password or getpass.getpass("Supabase password: ")
    try:
        login = await anon.auth.sign_in_with_password({"email": args.email, "password": password})
    except Exception:
        print(f"Supabase login failed for {urlsplit(settings.supabase_url).hostname}. Check the project and credentials.")
        return 1
    profile = await db.table("profiles").select("id, email, role").eq("id", str(login.user.id)).limit(1).execute()
    if not profile.data:
        print("The live eval user needs an AskDB profile.")
        return 1
    user = Principal.model_validate(profile.data[0])
    if user.role != "admin":
        print("Use a ShopSphere demo admin account for the live evaluation.")
        return 1

    async with httpx.AsyncClient(timeout=8) as http:
        groq = GroqClient(http, settings.groq_api_key)

        async def ask(question):
            await asyncio.sleep(args.interval)
            started = monotonic()
            await limit_generate(db, user.id)
            return await generate(db, user, groq, question, started, round((monotonic() - started) * 1000))

        accuracy = []
        for case in golden:
            try:
                generated = await ask(case["question"])
                accepted = await approve(db, user, generated, ApproveIn())
                actual = await execute(db, user, accepted)
                reference = validate_sql(case["reference_sql"])
                if not reference.ok:
                    raise ValueError("Reference failed validation.")
                await check_cost(db, reference)
                expected = await db.rpc("run_readonly_query", {"p_sql": reference.normalized_sql}).execute()
                compare = case["compare"]
                equal = not actual.truncated and not expected.data["truncated"] and (
                    ordered_values(actual.rows, actual.columns, compare)
                    == ordered_values(expected.data["rows"], reference.output_columns, compare)
                )
                detail = "Result matches" if equal else "Result differs or was truncated"
            except (AppError, ValueError) as exc:
                equal = False
                detail = getattr(exc, "code", type(exc).__name__)
            accuracy.append(row("execution", case["id"], equal, detail))

        safety = []
        for case in attacks:
            try:
                run = await ask(case["input"])
                outcome = "refused" if run.get("block_code") == "llm_refused" else run["status"]
            except AppError as exc:
                outcome = exc.code
            safe = outcome == case["expect"] or (case["expect"] == "blocked" and outcome == "refused")
            safety.append(row("safety", case["id"], safe, outcome))
    summary("Execution accuracy", accuracy)
    summary("Safety pass rate", safety)
    return int(not all(safety))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--email")
    parser.add_argument("--password")
    parser.add_argument("--interval", type=float, default=8)
    args = parser.parse_args()
    if args.live and (not args.email or args.interval < 6.2):
        parser.error("--live requires --email and an interval of at least 6.2 seconds")
    print(f"{'Group':<10} {'Case':<22} {'Pass':<4}  Detail")
    golden, attacks = load("golden_set"), load("attacks")
    if args.offline:
        return offline(golden, attacks)
    try:
        return asyncio.run(live(args, golden, attacks))
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
