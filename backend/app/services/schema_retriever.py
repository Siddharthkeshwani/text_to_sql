import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from rapidfuzz import fuzz
from rapidfuzz.distance import DamerauLevenshtein

from ..schemas.schema import Catalog, Kind, SearchItem, Table, Metric

CATALOG_PATH = Path(__file__).resolve().parents[1] / "catalog"
CATALOG = Catalog.model_validate_json((CATALOG_PATH / "catalog.json").read_text(encoding="utf-8-sig"))
EXAMPLES = json.loads((CATALOG_PATH / "examples.json").read_text(encoding="utf-8-sig"))


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def match_contact_lookup(question: str) -> dict | None:
    normalized = words(question)
    for example in EXAMPLES:
        aliases = example.get("contact_lookup_aliases")
        if aliases is not None and any(
            normalized == words(phrase) for phrase in [example["question"], *aliases]
        ):
            return example
    return None


def token_score(a: str, b: str) -> float:
    if a == b or a.rstrip("s") == b.rstrip("s"):
        return 1
    distance = DamerauLevenshtein.distance(a, b)
    if len(a) >= 4 and len(b) >= 4 and distance <= (2 if min(len(a), len(b)) >= 6 else 1):
        return 1 - distance / max(len(a), len(b))
    return 0


@dataclass
class Context:
    tables: list[Table]
    glossary: list[Metric]
    examples: list[tuple[float, dict]]


class Retriever(Protocol):
    def search(self, query: str, kind: Kind | None = None) -> list[SearchItem]: ...
    def retrieve(self, question: str, table_limit: int = 3) -> Context: ...


class InProcessRetriever:
    def search(self, query: str, kind: Kind | None = None) -> list[SearchItem]:
        tokens = [word for word in words(query) if len(word) > 2]

        def score(name: str, description: str, synonyms: list[str]) -> float:
            fields = [(3, words(name)), (2, words(description)), (2, words(" ".join(synonyms)))]
            return round(sum(
                max((weight * token_score(token, value) for weight, values in fields for value in values), default=0)
                for token in tokens
            ) / (3 * max(len(tokens), 1)), 4)

        items: list[SearchItem] = []

        def add(item_kind: Kind, name: str, description: str, synonyms: list[str], table: str | None = None):
            if kind is None or kind == item_kind:
                relevance = score(name, description, synonyms)
                if not query.strip() or relevance:
                    items.append(SearchItem(kind=item_kind, name=name, description=description, table=table, score=relevance))

        for table in CATALOG.tables:
            add("table", table.name, table.description, table.synonyms, table.name)
            for column in table.columns:
                add("column", column.name, column.description, [table.name], table.name)
        for metric in CATALOG.glossary:
            add("glossary", metric.name, metric.description, metric.synonyms)
        for example in EXAMPLES:
            add("example", example["question"], example["explanation"], [])
        return sorted(items, key=lambda item: (-item.score, item.kind, item.name))

    def retrieve(self, question: str, table_limit: int = 3) -> Context:
        hits = self.search(question)
        scores: dict[str, float] = {}
        for hit in hits:
            if hit.table:
                scores[hit.table] = max(scores.get(hit.table, 0), hit.score * (1 if hit.kind == "table" else .8))
        chosen = set(sorted(scores, key=scores.__getitem__, reverse=True)[:table_limit])
        glossary_hits = {hit.name for hit in hits if hit.kind == "glossary" and hit.score >= 0.1}
        glossary = [metric for metric in CATALOG.glossary if metric.name in glossary_hits]
        for metric in glossary:
            chosen.update(metric.tables)
        chosen.update(
            related for table in CATALOG.tables if table.name in chosen for related in table.related
        )
        tables = [table for table in CATALOG.tables if table.name in chosen] or CATALOG.tables
        cleaned = " ".join(words(question))
        examples = sorted(
            [(fuzz.ratio(cleaned, " ".join(words(item["question"]))) / 100, item)
             for item in EXAMPLES if "contact_lookup_aliases" not in item],
            key=lambda item: -item[0],
        )[:3]
        return Context(tables, glossary, examples)


retriever: Retriever = InProcessRetriever()
