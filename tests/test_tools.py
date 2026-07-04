from typing import Any

from lens_mcp.main import build_server
from lens_mcp.settings import Settings


def test_server_can_be_built_without_database_connection() -> None:
    allowed_tables: Any = "public.customers"
    server = build_server(Settings(allowed_tables=allowed_tables))

    assert server is not None
