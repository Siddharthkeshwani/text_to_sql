from fastapi import APIRouter

from ..deps import CurrentUser
from ..schemas.common import Principal

router = APIRouter()


@router.get("/me", response_model=Principal)
async def me(user: CurrentUser):
    return user
