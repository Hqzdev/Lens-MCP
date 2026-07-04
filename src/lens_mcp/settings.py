from functools import lru_cache
from typing import Annotated, Any

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from lens_mcp.errors import ConfigurationError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LENS_", env_file=".env", extra="ignore")

    database_url: str = ""
    allowed_tables: Annotated[tuple[str, ...], NoDecode] = Field(default_factory=tuple)
    default_row_limit: int = 100
    max_row_limit: int = 1000
    statement_timeout_ms: int = 5000
    schema_name: str = "public"

    @field_validator("allowed_tables", mode="before")
    @classmethod
    def parse_allowed_tables(cls, value: Any) -> tuple[str, ...]:
        if value is None or value == "":
            return tuple()
        if isinstance(value, str):
            return tuple(normalize_table_name(item) for item in value.split(",") if item.strip())
        if isinstance(value, list | tuple | set):
            return tuple(normalize_table_name(str(item)) for item in value if str(item).strip())
        raise ConfigurationError("allowed_tables must be a comma-separated string or a sequence")

    @field_validator("schema_name")
    @classmethod
    def parse_schema_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ConfigurationError("schema_name cannot be empty")
        return normalized

    @model_validator(mode="after")
    def validate_limits(self) -> "Settings":
        if self.default_row_limit <= 0:
            raise ConfigurationError("default_row_limit must be greater than zero")
        if self.max_row_limit <= 0:
            raise ConfigurationError("max_row_limit must be greater than zero")
        if self.default_row_limit > self.max_row_limit:
            raise ConfigurationError("default_row_limit cannot exceed max_row_limit")
        if self.statement_timeout_ms <= 0:
            raise ConfigurationError("statement_timeout_ms must be greater than zero")
        return self

    @property
    def allowed_table_set(self) -> frozenset[str]:
        return frozenset(self.allowed_tables)


def normalize_table_name(value: str) -> str:
    return ".".join(part.strip().strip('"').lower() for part in value.split(".") if part.strip())


@lru_cache
def load_settings() -> Settings:
    return Settings()
