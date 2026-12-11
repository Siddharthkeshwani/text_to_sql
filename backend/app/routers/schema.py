from typing import Annotated

from fastapi import APIRouter, Query

from ..deps import CurrentUser
from ..schemas.common import Page
from ..schemas.schema import Catalog, Kind, SearchItem
from ..services.schema_retriever import CATALOG, retriever

router = APIRouter(prefix="/schema")


@router.get("", response_model=Catalog)
async def schema(_user: CurrentUser):
    return CATALOG


@router.get("/search", response_model=Page[SearchItem])
async def search(
    _user: CurrentUser,
    q: Annotated[str, Query(max_length=200)] = "",
    kind: Kind | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    matches = retriever.search(q.strip(), kind)
    return Page[SearchItem](
        items=matches[offset:offset + limit], total=len(matches), limit=limit, offset=offset,
        has_more=offset + limit < len(matches),
    )
