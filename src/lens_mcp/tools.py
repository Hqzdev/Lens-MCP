from collections.abc import Callable
from typing import Any, TypeVar

from mcp.server.fastmcp import FastMCP
from mcp.shared.exceptions import McpError
from mcp.types import ErrorData

from lens_mcp.database import PostgresGateway
from lens_mcp.errors import LensError
from lens_mcp.security import SecurityPolicy, SqlSecurityValidator
from lens_mcp.settings import Settings

ToolResult = TypeVar("ToolResult")


class LensToolset:
    def __init__(self, settings: Settings) -> None:
        policy = SecurityPolicy(
            allowed_tables=settings.allowed_table_set,
            default_row_limit=settings.default_row_limit,
            max_row_limit=settings.max_row_limit,
        )
        self._database = PostgresGateway(settings)
        self._security = SqlSecurityValidator(policy)

    def register(self, server: FastMCP) -> None:
        @server.tool()
        def list_tables() -> list[str]:
            return self._as_mcp_result(self.list_tables)

        @server.tool()
        def describe_table(table_name: str) -> list[dict[str, Any]]:
            return self._as_mcp_result(lambda: self.describe_table(table_name))

        @server.tool()
        def sample_table(table_name: str, limit: int | None = None) -> dict[str, Any]:
            return self._as_mcp_result(lambda: self.sample_table(table_name, limit))

        @server.tool()
        def query(sql: str) -> dict[str, Any]:
            return self._as_mcp_result(lambda: self.query(sql))

    def list_tables(self) -> list[str]:
        return self._database.list_tables()

    def describe_table(self, table_name: str) -> list[dict[str, Any]]:
        normalized = self._security.ensure_table_allowed(table_name)
        columns = self._database.describe_table(normalized)
        return [
            {
                "name": column.name,
                "data_type": column.data_type,
                "is_nullable": column.is_nullable,
                "default": column.default,
                "ordinal_position": column.ordinal_position,
            }
            for column in columns
        ]

    def sample_table(self, table_name: str, limit: int | None) -> dict[str, Any]:
        normalized = self._security.ensure_table_allowed(table_name)
        clamped_limit = self._security.clamp_limit(limit)
        result = self._database.sample_table(normalized, clamped_limit)
        return {
            "rows": result.rows,
            "row_count": result.row_count,
            "limit": result.limit,
        }

    def query(self, sql: str) -> dict[str, Any]:
        validated = self._security.validate(sql)
        result = self._database.execute_select(validated.sql, validated.limit)
        return {
            "rows": result.rows,
            "row_count": result.row_count,
            "limit": result.limit,
            "tables": sorted(validated.tables),
        }

    def _as_mcp_result(self, action: Callable[[], ToolResult]) -> ToolResult:
        try:
            return action()
        except LensError as error:
            raise McpError(
                ErrorData(
                    code=-32602,
                    message=str(error),
                    data={"error_type": error.__class__.__name__},
                )
            ) from error
