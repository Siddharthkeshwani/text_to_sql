from typing import Literal

from pydantic import BaseModel

Kind = Literal["table", "column", "glossary", "example"]


class Column(BaseModel):
    name: str
    type: str
    description: str
    sensitive: bool


class Table(BaseModel):
    name: str
    description: str
    synonyms: list[str]
    related: list[str]
    columns: list[Column]


class Metric(BaseModel):
    name: str
    description: str
    synonyms: list[str]
    tables: list[str]


class Catalog(BaseModel):
    tables: list[Table]
    glossary: list[Metric]
    sample_questions: list[str]


class SearchItem(BaseModel):
    kind: Kind
    name: str
    description: str
    table: str | None = None
    score: float
