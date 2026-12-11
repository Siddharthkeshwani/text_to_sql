import asyncio
import re
from time import monotonic

import httpx
from pydantic import BaseModel

from ..config import CIRCUIT_SECONDS, GROQ_URL, MODEL_SECONDS
from ..schemas.queries import Attempt


class GroqClient:
    def __init__(self, http: httpx.AsyncClient, key: str | None):
        self.http, self.key = http, key
        self.open_until: dict[str, float] = {}

    async def attempt(
        self, model: str, messages: list[dict], schema: type[BaseModel],
        deadline: float, budget, chain: list[Attempt],
    ):
        started = monotonic()
        outcome = "skipped"
        try:
            if not self.key or self.open_until.get(model, 0) > started:
                outcome = "circuit_open" if self.key else "unconfigured"
                return None
            if deadline <= started:
                outcome = "deadline"
                return None
            await budget()
            async with asyncio.timeout(min(deadline - monotonic(), MODEL_SECONDS)):
                response = await self.http.post(
                    GROQ_URL,
                    headers={"Authorization": f"Bearer {self.key}"},
                    json={
                        "model": model, "messages": messages, "temperature": 0,
                        "max_tokens": 700, "response_format": {"type": "json_object"},
                        **({"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}),
                    },
                )
            if response.status_code == 429 or response.status_code >= 500:
                outcome = f"http_{response.status_code}"
                self.open_until[model] = monotonic() + CIRCUIT_SECONDS
                retry = response.headers.get("retry-after", "")
                if retry.isdecimal() and len(retry) <= 2 and 0 < int(retry) <= 2:
                    if monotonic() + int(retry) < deadline:
                        await asyncio.sleep(int(retry))
                return None
            if response.is_error:
                outcome = f"http_{response.status_code}"
                if response.status_code in (403, 404):
                    self.open_until[model] = monotonic() + CIRCUIT_SECONDS
                return None
            try:
                content = response.json()["choices"][0]["message"]["content"].strip()
                content = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", content, flags=re.IGNORECASE)
                result = schema.model_validate_json(content)
            except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                outcome = "invalid_json"
                return None
            outcome = "ok"
            return result
        except (TimeoutError, httpx.TimeoutException):
            outcome = "timeout"
            return None
        except httpx.TransportError:
            outcome = "transport_error"
            return None
        finally:
            chain.append(Attempt(model=model, outcome=outcome, ms=round((monotonic() - started) * 1000)))
