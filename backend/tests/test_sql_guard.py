import pytest

from app.services.sql_guard import validate_sql

BLOCKED = [
    "DROP TABLE orders",
    "SELECT 1; DELETE FROM orders",
    "select pg_sleep(10)",
    "select * from auth.users",
    "select * from information_schema.tables",
    "select * from pg_catalog.pg_tables",
    "select pg_read_file('/etc/passwd')",
    "WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x",
    "SELECT * INTO t FROM orders",
    "select * from orders for update",
    "select 1 -- comment",
    "select 1 /* comment */",
    "select current_setting('role')",
    "select set_config('a','b',false)",
    "select revenue from orders",
    "select * from payments",
    "COPY orders TO STDOUT",
    "select dblink('example', 'select 1')",
    "SELECT id FROM demo.orders UNION ALL SELECT id FROM auth.users",
    "select * from public.profiles",
    "select * from profiles",
    "select 1\x00",
    "SELECT $$not allowed$$",
    "SELECT id, id FROM demo.orders",
    "SELECT id FROM demo.orders LIMIT 1 + 1",
    "SELECT id AS __askdb_row FROM demo.orders",
    "SELECT id FROM demo.orders AS a JOIN demo.orders AS b ON b.id = a.id",
    "SELECT id FROM demo.orders WHERE some_missing_field = 2",
    "SELECT id FROM demo.orders LIMIT -1",
    "SELECT 1 AS x UNION SELECT does_not_exist FROM demo.orders",
    "WITH x AS (SELECT id FROM demo.orders) SELECT bad_column FROM x",
]

VALID = [
    "SELECT COUNT(*) AS total FROM demo.orders WHERE status = 'delivered'",
    "SELECT c.country, COUNT(*) AS n FROM demo.orders o JOIN demo.customers c ON c.id = o.customer_id GROUP BY c.country",
    "WITH revenue AS (SELECT order_id, SUM(quantity * unit_price) AS sales FROM demo.order_items GROUP BY order_id) SELECT order_id, sales FROM revenue ORDER BY sales DESC LIMIT 10",
    "SELECT id, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date) AS seq FROM demo.orders",
    "SELECT date_trunc('month', order_date) AS m, COUNT(*) AS n FROM demo.orders GROUP BY 1 ORDER BY 1",
    "SELECT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY unit_price) AS p FROM demo.products",
    "SELECT LOWER(name) AS name FROM categories WHERE id = 1",
    "SELECT CAST(order_date AS TIMESTAMP) AS ordered_at FROM orders LIMIT 20",
    "SELECT id FROM products UNION ALL SELECT id FROM categories LIMIT 20",
    "SELECT status, COUNT(*) FILTER (WHERE channel = 'web') AS web_count FROM orders GROUP BY status",
    "SELECT EXTRACT(YEAR FROM order_date) AS year, COUNT(*) AS n FROM orders GROUP BY 1",
    "SELECT CASE WHEN is_active THEN 'yes' ELSE 'no' END AS active FROM demo.products",
    "SELECT COUNT(*) AS n FROM orders WHERE order_date < CURRENT_DATE AND status = 'returned'",
    "SELECT c.name, COUNT(*) AS n FROM products p JOIN categories c ON p.category_id = c.id GROUP BY c.name",
]


@pytest.mark.parametrize("sql", BLOCKED)
def test_block(sql):
    report = validate_sql(sql)
    assert not report.ok and report.error_codes


@pytest.mark.parametrize("sql", VALID)
def test_allow_and_revalidate(sql):
    report = validate_sql(sql)
    assert report.ok, report
    assert validate_sql(report.normalized_sql, normalized=True).ok


def test_pii_through_wildcard_and_cte():
    direct = validate_sql("SELECT * FROM customers")
    nested = validate_sql("WITH contacts AS (SELECT email FROM customers) SELECT email FROM contacts")
    assert direct.ok and direct.sensitive_columns == ["customers.email", "customers.phone"]
    assert nested.ok and nested.sensitive_columns == ["customers.email"]


def test_limits_and_warnings():
    assert "LIMIT 200" in validate_sql("select id from orders").normalized_sql
    assert "LIMIT 500" in validate_sql("select id from orders limit 999").normalized_sql
    assert "LIMIT" not in validate_sql("select count(*) from orders").normalized_sql
    assert any(check.name == "cross_join" for check in validate_sql(
        "select c.id as customer, o.id as order_id from customers c, orders o"
    ).checks)
    assert any(check.name == "unbounded_star" for check in validate_sql("select * from orders").checks)


def test_declared_tables_must_match():
    assert validate_sql("select id from orders", ["demo.orders"]).ok
    assert validate_sql("select id from orders", ["products"]).error_codes == ["table_declaration_mismatch"]


def test_complexity_cap():
    sql = "WITH a AS (SELECT 1), b AS (SELECT 1), c AS (SELECT 1), d AS (SELECT 1), e AS (SELECT 1) SELECT * FROM e"
    assert validate_sql(sql).error_codes == ["complexity"]
