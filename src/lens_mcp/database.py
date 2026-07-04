from collections.abc import Sequence
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from lens_mcp.errors import ConfigurationError, DatabaseError
from lens_mcp.models import QueryResult, TableColumn
from lens_mcp.settings import Settings, normalize_table_name


class PostgresGateway:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def list_tables(self) -> list[str]:
        allowed_names = self._allowed_unqualified_names()
        if not allowed_names:
            return []
        rows = self._fetch_all(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = %s
              AND table_type = 'BASE TABLE'
              AND table_name = ANY(%s)
            ORDER BY table_name
            """,
            (self._settings.schema_name, allowed_names),
        )
        return [str(row["table_name"]) for row in rows]

    def describe_table(self, table_name: str) -> list[TableColumn]:
        normalized = normalize_table_name(table_name)
        rows = self._fetch_all(
            """
            SELECT column_name, data_type, is_nullable, column_default, ordinal_position
            FROM information_schema.columns
            WHERE table_schema = %s
              AND table_name = %s
            ORDER BY ordinal_position
            """,
            (self._settings.schema_name, self._unqualified_name(normalized)),
        )
        return [
            TableColumn(
                name=str(row["column_name"]),
                data_type=str(row["data_type"]),
                is_nullable=str(row["is_nullable"]) == "YES",
                default=(
                    row["column_default"]
                    if row["column_default"] is None
                    else str(row["column_default"])
                ),
                ordinal_position=int(row["ordinal_position"]),
            )
            for row in rows
        ]

    def sample_table(self, table_name: str, limit: int) -> QueryResult:
        query = sql.SQL("SELECT * FROM {}.{} LIMIT {}").format(
            sql.Identifier(self._settings.schema_name),
            sql.Identifier(self._unqualified_name(table_name)),
            sql.Literal(limit),
        )
        rows = self._fetch_all(query)
        return QueryResult(rows=rows, row_count=len(rows), limit=limit)

    def execute_select(self, safe_sql: str, limit: int | None) -> QueryResult:
        rows = self._fetch_all(safe_sql)
        return QueryResult(rows=rows, row_count=len(rows), limit=limit)

    def _fetch_all(
        self,
        query: str | sql.SQL | sql.Composed,
        parameters: Sequence[Any] | None = None,
    ) -> list[dict[str, Any]]:
        self._require_database_url()
        try:
            with (
                psycopg.connect(self._settings.database_url, row_factory=dict_row) as connection,
                connection.cursor() as cursor,
            ):
                cursor.execute(
                    sql.SQL("SET LOCAL statement_timeout = {}").format(
                        sql.Literal(self._settings.statement_timeout_ms)
                    )
                )
                cursor.execute(query, parameters)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except psycopg.Error as error:
            raise DatabaseError(str(error)) from error

    def _require_database_url(self) -> None:
        if not self._settings.database_url:
            raise ConfigurationError("LENS_DATABASE_URL is required for database tools")

    def _allowed_unqualified_names(self) -> list[str]:
        return sorted(self._unqualified_name(table) for table in self._settings.allowed_tables)

    def _unqualified_name(self, table_name: str) -> str:
        normalized = normalize_table_name(table_name)
        return normalized.split(".")[-1]
