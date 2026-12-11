from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class Health(BaseModel):
    status: str = "ok"


class ConfigHealth(BaseModel):
    supabase_url: bool
    anon_key: bool
    service_role_key: bool
    groq_api_key: bool
    supabase_host: str | None
    env: str


class DbHealth(BaseModel):
    rpc_ok: bool
    demo_tables_found: int


@router.get("/health", response_model=Health)
async def health():
    return Health()


@router.get("/health/config", response_model=ConfigHealth)
async def config_health(request: Request):
    settings = request.app.state.settings
    return ConfigHealth(
        supabase_url=bool(settings.supabase_url),
        anon_key=bool(settings.supabase_anon_key),
        service_role_key=bool(settings.supabase_service_role_key),
        groq_api_key=bool(settings.groq_api_key),
        supabase_host=urlsplit(settings.supabase_url).hostname,
        env=request.app.state.mode,
    )


@router.get("/health/db", response_model=DbHealth)
async def db_health(request: Request):
    db = request.app.state.db
    try:
        probe = await db.rpc("run_readonly_query", {"p_sql": "SELECT 1 AS probe"}).execute()
        count = await db.rpc("demo_table_count").execute()
        return DbHealth(rpc_ok=probe.data["rows"] == [{"probe": 1}], demo_tables_found=count.data)
    except Exception as exc:
        from ..errors import log

        log("db_health_failed", exception=type(exc).__name__)
        return DbHealth(rpc_ok=False, demo_tables_found=0)
