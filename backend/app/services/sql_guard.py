import re

from sqlglot import ErrorLevel, exp, parse
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope
from sqlglot.schema import MappingSchema

from ..schemas.queries import Check, ValidationReport
from .schema_retriever import CATALOG

TABLES = {table.name: table for table in CATALOG.tables}
SENSITIVE = {(table.name, column.name) for table in CATALOG.tables for column in table.columns if column.sensitive}
SCHEMA = MappingSchema({"demo": {
    table.name: {column.name: column.type for column in table.columns} for table in CATALOG.tables
}}, dialect="postgres")
FORBIDDEN = {
    "Insert", "Update", "Delete", "Merge", "Drop", "Create", "Alter", "TruncateTable",
    "Command", "Copy", "Set", "Transaction", "Grant", "Into", "Lock", "Execute",
    "Pivot", "TableSample", "Placeholder", "Parameter", "SessionParameter", "Collate",
    "Lateral", "Unnest", "Values", "PropertyEQ", "MatchRecognize", "JSONTable",
}
FUNCTIONS = set("""
    COUNT SUM AVG MIN MAX STDDEV STDDEV_POP STDDEV_SAMP VARIANCE VARIANCE_POP VARIANCE_SAMP
    DATE_TRUNC TIMESTAMP_TRUNC EXTRACT CURRENT_DATE CURRENT_TIMESTAMP NOW AGE TO_CHAR TIME_TO_STR
    COALESCE NULLIF ROUND CEIL FLOOR ABS LOWER UPPER LENGTH CONCAT SUBSTRING TRIM
    GREATEST LEAST ROW_NUMBER RANK DENSE_RANK LAG LEAD NTILE PERCENTILE_CONT PERCENTILE_DISC
    STRING_AGG GROUP_CONCAT CAST CASE IF AND OR
""".split())
TYPES = set("""
    BIGINT INT SMALLINT TINYINT TEXT VARCHAR CHAR BOOLEAN DATE TIMESTAMP TIMESTAMPTZ
    TIME TIMETZ INTERVAL DECIMAL FLOAT DOUBLE
""".split())
RAW_DISALLOWED = re.compile(r";|--|/\*|\*/|\$[A-Za-z_][A-Za-z_0-9]*\$|\$\$|\x00")


def validate_sql(sql: str, declared_tables: list[str] | None = None, *, normalized: bool = False) -> ValidationReport:
    checks: list[Check] = []
    rules: dict = {}

    def check(code: str, passed: bool, detail: str, severity="error"):
        checks.append(Check(name=code, passed=passed, severity=severity, detail=detail))

    def report(normalized_sql=None):
        codes = list(dict.fromkeys(check.name for check in checks if not check.passed and check.severity == "error"))
        return ValidationReport(
            ok=not codes, normalized_sql=normalized_sql, checks=checks, error_codes=codes, **rules
        )

    if not sql.strip() or len(sql) > (12000 if normalized else 4000) or RAW_DISALLOWED.search(sql):
        check("statement_text", False, "Use one statement without separators, comments or dollar quotes within the SQL size limit.")
        return report()
    try:
        statements = parse(sql, read="postgres", error_level=ErrorLevel.RAISE)
    except (SqlglotError, RecursionError):
        check("syntax", False, "PostgreSQL parsing failed.")
        return report()
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.Union)):
        check("statement_type", False, "Only one SELECT or UNION is permitted.")
        return report()
    tree = statements[0]
    if any(type(node).__name__ in FORBIDDEN for node in tree.walk()):
        check("forbidden_expression", False, "The statement contains a construct outside the read-only SQL subset.")
        return report()
    check("read_only", True, "One SELECT statement with no write or locking constructs.")

    for node in tree.walk():
        if isinstance(node, exp.Func):
            name = node.name.upper() if isinstance(node, exp.Anonymous) else node.sql_name()
            if name not in FUNCTIONS or isinstance(node.parent, exp.Dot):
                check("forbidden_function", False, "The statement uses a function outside the analytics allowlist.")
                return report()
        if isinstance(node, exp.DataType) and node.this.name not in TYPES:
            check("forbidden_type", False, "The statement uses a cast outside the built-in type allowlist.")
            return report()
        if isinstance(node, exp.Identifier) and (
            len(node.name.encode("utf-8")) > 63 or node.name.casefold().startswith("__askdb_")
        ):
            check("forbidden_identifier", False, "An identifier is reserved or exceeds PostgreSQL’s size limit.")
            return report()

    all_tables = list(tree.find_all(exp.Table))
    for table in all_tables:
        if table.catalog or table.db and table.db != "demo":
            check("forbidden_schema", False, "Only relations in the demo schema are permitted.")
            return report()
        if not isinstance(table.this, exp.Identifier):
            check("forbidden_function", False, "Table-valued functions are outside the analytics allowlist.")
            return report()

    joins = list(tree.find_all(exp.Join))
    ctes = list(tree.find_all(exp.CTE))
    depth = max((sum(isinstance(parent, (exp.Subquery, exp.CTE)) for parent in ancestors(node))
                 for node in tree.find_all(exp.Select)), default=0)
    rules.update(join_count=len(joins), has_cte=bool(ctes), has_window=tree.find(exp.Window) is not None)
    if len(joins) > 5 or len(ctes) > 4 or depth > 3 or any(node.args.get("recursive") for node in tree.find_all(exp.With)):
        check("complexity", False, "Use at most five joins, four non-recursive CTEs and three nested query levels.")
        return report()

    try:
        scopes = traverse_scope(tree)
        seen = set()
        for scope in scopes:
            for _, source in scope.selected_sources.values():
                if isinstance(source, exp.Table):
                    name = source.name if source.this.quoted else source.name.lower()
                    if name not in TABLES:
                        check("unknown_table", False, "A relation is absent from the ShopSphere catalog.")
                        return report()
                    seen.add(name)
                    source.set("db", exp.to_identifier("demo"))
        rules["tables"] = sorted(seen)
        if declared_tables is not None:
            declared = {table.lower().removeprefix("demo.") for table in declared_tables}
            if declared != seen:
                check("table_declaration_mismatch", False, "Declared tables differ from the tables referenced by SQL.")
                return report()

        bare_stars = [
            (scope, column) for scope in scopes if isinstance(scope.expression, exp.Select)
            for column in scope.expression.expressions if column.is_star
        ]
        unbounded_star = any(
            not scope.expression.args.get("limit") and any(
                isinstance(source, exp.Table) and source.name.lower() in {"orders", "order_items"}
                and (not isinstance(column, exp.Column) or alias == column.table)
                for alias, (_, source) in scope.selected_sources.items()
            )
            for scope, column in bare_stars
        )
        qualified = qualify(tree, dialect="postgres", schema=SCHEMA, identify=False)
        references: set[tuple[str, str]] = set()
        for scope in traverse_scope(qualified):
            for column in scope.columns:
                source = scope.sources.get(column.table)
                if isinstance(source, exp.Table):
                    references.add((source.name, column.name))
        if any(name not in {column.name for column in TABLES[table].columns} for table, name in references):
            check("unknown_column", False, "A column is absent from the ShopSphere catalog.")
            return report()
        rules["columns"] = sorted(f"{table}.{name}" for table, name in references)
        rules["sensitive_columns"] = sorted(f"{table}.{name}" for table, name in references & SENSITIVE)
    except (SqlglotError, RecursionError, KeyError, ValueError):
        check("unknown_column", False, "A column is missing, ambiguous, or cannot be resolved to a catalog table.")
        return report()
    check("catalog", True, "Tables and columns resolve against the ShopSphere catalog.")
    check("complexity", True, "Joins and nested queries fit the complexity limits.")

    if any(join.kind == "CROSS" or (not join.args.get("on") and not join.args.get("using")) for join in joins):
        check("cross_join", False, "A join has no explicit matching condition.", "warning")
    if unbounded_star:
        check("unbounded_star", False, "A wildcard selects all order columns without an explicit limit.", "warning")
    if rules["sensitive_columns"]:
        check("pii", False, "The statement references customer contact information.", "warning")

    outputs = [selection.output_name for selection in qualified.selects]
    if not outputs or not all(outputs) or len(outputs) != len(set(outputs)):
        check("output_columns", False, "Use a unique name or SQL alias for each output column.")
        return report()
    rules["output_columns"] = outputs

    for query in qualified.find_all(exp.Select, exp.Union):
        limit = query.args.get("limit")
        if limit:
            number = limit.expression
            if not isinstance(limit, exp.Limit) or not isinstance(number, exp.Literal) or not number.is_int or int(number.this) < 0:
                check("limit", False, "LIMIT must be a nonnegative integer.")
                return report()
            if int(number.this) > 500:
                limit.set("expression", exp.Literal.number(500))
                check("limit_clamped", True, "An explicit LIMIT was capped at 500.", "info")

    aggregate = isinstance(qualified, exp.Select) and (
        qualified.args.get("group") or any(
            any(isinstance(node, exp.AggFunc) and not any(
                isinstance(parent, (exp.Window, exp.Subquery)) for parent in ancestors(node, stop=qualified)
            ) for node in selection.walk())
            for selection in qualified.selects
        )
    )
    if qualified.args.get("limit") is None and not aggregate:
        qualified = qualified.limit(200)
        check("limit_added", True, "Added LIMIT 200 to the query.", "info")

    try:
        normalized_sql = qualified.sql(dialect="postgres", pretty=True, unsupported_level=ErrorLevel.RAISE)
    except (SqlglotError, RecursionError):
        check("syntax", False, "The statement cannot be rendered as PostgreSQL.")
        return report()
    if len(normalized_sql) > 12000 or RAW_DISALLOWED.search(normalized_sql):
        check("statement_text", False, "Normalized SQL exceeds sandbox restrictions.")
        return report()
    return report(normalized_sql)


def ancestors(node, stop=None):
    parent = node.parent
    while parent is not None and parent is not stop:
        yield parent
        parent = parent.parent
