from functools import lru_cache

from supabase import AsyncClient, acreate_client
from supabase.lib.client_options import AsyncClientOptions

from .config import Settings


@lru_cache
def _client_options() -> dict:
    return {
        "persist_session": False, "auto_refresh_token": False,
        "postgrest_client_timeout": 5, "postgrest_client_retry": False,
    }


async def make_clients(settings: Settings) -> tuple[AsyncClient, AsyncClient]:
    anon = await acreate_client(
        settings.supabase_url, settings.supabase_anon_key, AsyncClientOptions(**_client_options())
    )
    service = await acreate_client(
        settings.supabase_url, settings.supabase_service_role_key, AsyncClientOptions(**_client_options())
    )
    return anon, service
