import re
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import ClientDisconnect

from .config import BODY_LIMIT
from .errors import error_response, log, request_id


class RequestMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        supplied = headers.get("x-request-id", "")
        identifier = supplied if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", supplied) else uuid4().hex
        token = request_id.set(identifier)
        started = False

        async def secure_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                output = MutableHeaders(scope=message)
                output["X-Request-ID"] = identifier
                output["X-Content-Type-Options"] = "nosniff"
                output["X-Frame-Options"] = "DENY"
                output["Referrer-Policy"] = "no-referrer"
                output["Cache-Control"] = "no-store"
                log("request_complete", method=scope["method"], status=message["status"])
            await send(message)

        try:
            size = headers.get("content-length")
            if size and (not size.isascii() or not size.isdecimal() or len(size) > 9 or int(size) > BODY_LIMIT):
                await error_response("validation_error", "Request body exceeds 64 KB.", 413)(
                    scope, receive, secure_send
                )
                return
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    raise ClientDisconnect()
                body.extend(message.get("body", b""))
                if len(body) > BODY_LIMIT:
                    await error_response("validation_error", "Request body exceeds 64 KB.", 413)(
                        scope, receive, secure_send
                    )
                    return
                if not message.get("more_body"):
                    break

            delivered = False

            async def replay():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            await self.app(scope, replay, secure_send)
        except ClientDisconnect:
            log("client_disconnected")
        except Exception as exc:
            log("internal_error", exception=type(exc).__name__)
            if not started:
                await error_response("internal_error", "The request could not be completed.", 500)(
                    scope, receive, secure_send
                )
        finally:
            request_id.reset(token)
