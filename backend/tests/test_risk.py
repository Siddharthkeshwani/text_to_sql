import pytest

from app.config import MODELS
from app.services.risk import score_risk
from app.services.sql_guard import validate_sql


@pytest.mark.parametrize(("sql", "arguments", "level"), [
    ("select id from orders", {}, "low"),
    ("select email from customers", {}, "high"),
    ("select o.id from orders o cross join customers c", {}, "high"),
    ("select id from orders", {"reviewer": "mismatch"}, "high"),
    ("select id from orders", {"reviewer": "unsure"}, "medium"),
    ("select id from orders", {"source": "example_library"}, "medium"),
    ("select * from orders", {"source": "example_library"}, "high"),
    ("select id from orders", {"confidence": .4}, "medium"),
    ("select id from orders", {"model": MODELS[1]}, "medium"),
])
def test_risk(sql, arguments, level):
    report = validate_sql(sql)
    assert report.ok
    assert score_risk(report, **arguments)[0] == level


def test_large_plan():
    report = validate_sql("select id from orders")
    report.plan_rows = 100_001
    assert score_risk(report)[0] == "high"
