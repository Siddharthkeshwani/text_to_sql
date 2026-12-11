from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MODELS = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b")
REVIEW_MODEL = "openai/gpt-oss-20b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
PIPELINE_SECONDS = 20
MODEL_SECONDS = 8
CIRCUIT_SECONDS = 60
EXAMPLE_THRESHOLD = 0.85
LLM_DAILY_BUDGET = 800
COST_BLOCK = 500_000
COST_HIGH = 5_000
PLAN_ROWS_HIGH = 100_000
ROW_CAP = 200
TIMEOUT_MS = 3000
DATA_RANGE = ("2025-01-01", "2026-11-30")
BODY_LIMIT = 64 * 1024


class ConfigError(Exception):
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    supabase_url: str
    supabase_anon_key: str = Field(repr=False)
    supabase_service_role_key: str = Field(repr=False)
    groq_api_key: str | None = Field(default=None, repr=False)

    @field_validator("supabase_url", "supabase_anon_key", "supabase_service_role_key", "groq_api_key")
    @classmethod
    def clean(cls, value: str | None) -> str | None:
        if value is not None and (
            not value or any(c.isspace() or c in "\"'" for c in value) or value.endswith("/")
        ):
            raise ValueError("contains whitespace, quotes, or a trailing slash")
        return value

    @field_validator("supabase_url")
    @classmethod
    def https_origin(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or value != f"https://{url.netloc}":
            raise ValueError("must be an HTTPS origin")
        return value

    @field_validator("supabase_anon_key", "supabase_service_role_key", "groq_api_key")
    @classmethod
    def key_shape(cls, value: str | None, info) -> str | None:
        import re

        if value is None:
            return value
        jwt = r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"
        prefix = "sb_publishable_" if info.field_name == "supabase_anon_key" else "sb_secret_"
        pattern = r"gsk_[A-Za-z0-9]{16,}" if info.field_name == "groq_api_key" else (
            rf"(?:{jwt}|{prefix}[A-Za-z0-9_-]{{12,}})"
        )
        if not re.fullmatch(pattern, value):
            raise ValueError("invalid key format")
        return value


class ProductionSettings(Settings):
    groq_api_key: str = Field(repr=False)


@lru_cache
def get_settings(mode: str = "production") -> Settings:
    model = Settings if mode == "test" else ProductionSettings
    try:
        return model(_env_file=Settings.model_config["env_file"])
    except ValidationError as exc:
        fields = sorted({str(error["loc"][0]).upper() for error in exc.errors()})
        raise ConfigError("Missing or invalid settings: " + ", ".join(fields)) from None
