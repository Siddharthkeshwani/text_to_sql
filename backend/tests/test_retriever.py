from app.services.query_pipeline import match_example
from app.services.schema_retriever import retriever


def test_typo_schema_retrieval():
    context = retriever.retrieve("revnue by catagory")
    assert {"orders", "order_items", "categories"} <= {table.name for table in context.tables}
    assert "revenue" in {term.name for term in context.glossary}
    assert len(context.examples) == 3


def test_filter_and_typo():
    matches = retriever.search("catagory", "table")
    assert matches[0].name == "categories"
    assert all(hit.kind == "table" for hit in matches)


def test_fallback_preserves_negation_and_numbers():
    for question, matches in [
        ("How many orders were delivered?", True),
        ("How many orders were not delivered?", False),
        ("Top 7 categories by revenue in 2026", False),
    ]:
        assert bool(match_example(question, retriever.retrieve(question))) is matches
