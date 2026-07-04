import os

import pytest

from lens_mcp.errors import QueryValidationError
from lens_mcp.settings import Settings
from lens_mcp.tools import LensToolset


@pytest.fixture
def toolset() -> LensToolset:
    database_url = os.getenv("LENS_INTEGRATION_DATABASE_URL")
    if not database_url:
        pytest.skip("LENS_INTEGRATION_DATABASE_URL is not set")
    return LensToolset(
        Settings(
            database_url=database_url,
            allowed_tables=("public.customers", "public.orders"),
            default_row_limit=2,
            max_row_limit=3,
            statement_timeout_ms=5000,
            schema_name="public",
        )
    )


def test_demo_database_tools(toolset: LensToolset) -> None:
    assert toolset.list_tables() == ["customers", "orders"]
    assert [column["name"] for column in toolset.describe_table("public.customers")] == [
        "id",
        "email",
        "full_name",
        "created_at",
    ]
    assert toolset.sample_table("public.customers", 2)["row_count"] == 2


def test_demo_database_query_is_limited(toolset: LensToolset) -> None:
    result = toolset.query("SELECT * FROM public.customers")

    assert result["row_count"] == 2
    assert result["limit"] == 2
    assert result["tables"] == ["public.customers"]


def test_demo_database_rejects_write_query(toolset: LensToolset) -> None:
    with pytest.raises(QueryValidationError):
        toolset.query("DELETE FROM public.customers")
