import json
import logging
from contextvars import ContextVar

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

request_id: ContextVar[str] = ContextVar("request_id", default="-")
logger = logging.getLogger("uvicorn.error")


def log(event: str, **detail) -> None:
    logger.info(json.dumps({"event": event, "request_id": request_id.get(), **detail}))


class AppError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, headers: dict | None = None):
        super().__init__(code)
        self.code, self.message, self.status, self.headers = code, message, status, headers


def error_response(code: str, message: str, status: int, headers: dict | None = None):
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_request: Request, exc: AppError):
        log("request_error", code=exc.code, status=exc.status)
        return error_response(exc.code, exc.message, exc.status, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        log("request_validation", fields=[str(item["loc"]) for item in exc.errors()])
        return error_response("validation_error", "Check the request fields and try again.", 422)

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        code, message = {
            404: ("not_found", "This endpoint does not exist."),
            405: ("method_not_allowed", "This method is unavailable for this endpoint."),
            429: ("rate_limited", "Try again after the rate limit resets."),
        }.get(exc.status_code, ("request_error", "The request could not be completed."))
        return error_response(code, message, exc.status_code, exc.headers)
