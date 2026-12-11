from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel

Role = Literal["analyst", "admin"]
T = TypeVar("T")


class Principal(BaseModel):
    id: UUID
    email: str
    role: Role


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
    has_more: bool
