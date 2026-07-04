from typing import Any

import pytest

from lens_mcp.errors import ConfigurationError
from lens_mcp.settings import Settings, load_settings, normalize_table_name


def test_allowed_tables_parse_from_csv() -> None:
    value: Any = "Public.Customers, public.orders "
    settings = Settings(allowed_tables=value)

    assert settings.allowed_tables == ("public.customers", "public.orders")


def test_default_limit_cannot_exceed_maximum() -> None:
    with pytest.raises(ConfigurationError):
        Settings(default_row_limit=1000, max_row_limit=100)


def test_table_name_normalization() -> None:
    assert normalize_table_name(' "Public"."Customers" ') == "public.customers"


def test_allowed_tables_parse_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    load_settings.cache_clear()
    monkeypatch.setenv("LENS_ALLOWED_TABLES", "public.customers,public.orders")

    settings = load_settings()

    assert settings.allowed_tables == ("public.customers", "public.orders")
    load_settings.cache_clear()
