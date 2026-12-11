import asyncio

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import ConfigError, Settings, get_settings
from .db import make_clients
from .errors import error_response, install_handlers, log
from .middleware import RequestMiddleware
from .routers import health, me, queries, schema
from .services.llm_client import GroqClient


class InitializeMiddleware:
    def __init__(self, app, owner: FastAPI, mode: str, settings: Settings | None):
        self.app, self.owner, self.mode, self.settings = app, owner, mode, settings
        self.lock = asyncio.Lock()
        self.http: httpx.AsyncClient | None = None

    async def initialize(self):
        state = self.owner.state
        async with self.lock:
            if not hasattr(state, "groq"):
                state.settings = self.settings or get_settings(self.mode)
                state.auth, state.db = await make_clients(state.settings)
                self.http = httpx.AsyncClient(timeout=8)
                state.groq = GroqClient(self.http, state.settings.groq_api_key)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "lifespan":
            await receive()
            try:
                await self.initialize()
            except ConfigError as exc:
                await send({"type": "lifespan.startup.failed", "message": str(exc)})
                return
            await send({"type": "lifespan.startup.complete"})
            await receive()
            if self.http is not None:
                await self.http.aclose()
            await send({"type": "lifespan.shutdown.complete"})
            return
        try:
            await self.initialize()
        except ConfigError as exc:
            log("configuration_error", reason=str(exc))
            if scope["type"] == "http":
                await error_response("internal_error", "The server configuration is incomplete.", 503)(
                    scope, receive, send
                )
            return
        await self.app(scope, receive, send)


def create_app(mode: str = "production", settings: Settings | None = None) -> FastAPI:
    application = FastAPI(title="AskDB", docs_url=None, redoc_url=None, openapi_url=None)
    application.state.mode = mode
    for router in (health.router, me.router, schema.router, queries.router):
        application.include_router(router, prefix="/api")
    install_handlers(application)
    if mode == "development":
        application.add_middleware(
            CORSMiddleware, allow_origins=["http://localhost:5173"],
            allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )
    application.add_middleware(InitializeMiddleware, owner=application, mode=mode, settings=settings)
    application.add_middleware(RequestMiddleware)
    return application


def create_dev_app() -> FastAPI:
    return create_app(mode="development")


app = create_app()
