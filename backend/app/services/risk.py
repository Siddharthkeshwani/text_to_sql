from ..config import COST_HIGH, MODELS, PLAN_ROWS_HIGH
from ..schemas.queries import RiskLevel, ValidationReport


def score_risk(
    report: ValidationReport,
    confidence: float | None = None,
    model: str | None = None,
    source: str = "llm",
    reviewer: str | None = None,
) -> tuple[RiskLevel, list[str]]:
    warnings = {check.name for check in report.checks if not check.passed and check.severity == "warning"}
    high = [
        (bool(report.sensitive_columns), "Customer contact information is referenced."),
        ("cross_join" in warnings, "A join has no explicit matching condition."),
        ((report.total_cost or 0) > COST_HIGH, "Estimated query cost exceeds 5,000."),
        ((report.plan_rows or 0) > PLAN_ROWS_HIGH, "The plan estimates over 100,000 rows."),
        (reviewer == "mismatch", "The AI reviewer flagged a mismatch."),
        (source == "example_library" and bool(warnings), "The example fallback has a validation warning."),
        (len(warnings) >= 2, "Multiple validation warnings need review."),
    ]
    medium = [
        (report.join_count >= 3, "The query uses three or more joins."),
        (report.has_window or report.has_cte, "The query uses a window function or CTE."),
        (confidence is not None and confidence < .7, "Model confidence is below 70%."),
        (bool(model and model != MODELS[0]), "A fallback generation model supplied the SQL."),
        (reviewer == "unsure", "The AI reviewer was unsure."),
        ("unbounded_star" in warnings, "The original wildcard did not specify a limit."),
    ]
    reasons = [message for active, message in high if active]
    if reasons:
        return "high", reasons
    reasons = [message for active, message in medium if active]
    if source == "example_library":
        return ("high" if reasons else "medium"), ["The SQL comes from the example library.", *reasons]
    return ("medium" if reasons else "low"), reasons
