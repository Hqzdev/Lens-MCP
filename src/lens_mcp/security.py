from dataclasses import dataclass
from typing import cast

import sqlglot
from sqlglot import exp

from lens_mcp.errors import QueryValidationError, TableAccessError
from lens_mcp.models import ValidatedQuery
from lens_mcp.settings import normalize_table_name


@dataclass(frozen=True)
class SecurityPolicy:
    allowed_tables: frozenset[str]
    default_row_limit: int
    max_row_limit: int


class SqlSecurityValidator:
    def __init__(self, policy: SecurityPolicy) -> None:
        self._policy = policy

    def validate(self, sql: str) -> ValidatedQuery:
        expression = self._parse_single_statement(sql)
        self._reject_non_select(expression)
        table_names = self._extract_table_names(expression)
        self._reject_disallowed_tables(table_names)
        limit = self._enforce_limit(expression)
        return ValidatedQuery(
            sql=expression.sql(dialect="postgres"),
            tables=frozenset(table_names),
            limit=limit,
        )

    def ensure_table_allowed(self, table_name: str) -> str:
        normalized = normalize_table_name(table_name)
        if normalized not in self._policy.allowed_tables:
            raise TableAccessError(f"Table is not allowed: {table_name}")
        return normalized

    def clamp_limit(self, limit: int | None) -> int:
        if limit is None:
            return self._policy.default_row_limit
        if limit <= 0:
            raise QueryValidationError("Limit must be greater than zero")
        return min(limit, self._policy.max_row_limit)

    def _parse_single_statement(self, sql: str) -> exp.Expression:
        if not sql.strip():
            raise QueryValidationError("SQL query cannot be empty")
        try:
            expressions = sqlglot.parse(sql, read="postgres")
        except sqlglot.errors.SqlglotError as error:
            raise QueryValidationError("SQL query cannot be parsed") from error
        if len(expressions) != 1:
            raise QueryValidationError("Only one SQL statement is allowed")
        expression = expressions[0]
        if expression is None:
            raise QueryValidationError("SQL query cannot be parsed")
        return cast(exp.Expression, expression)

    def _reject_non_select(self, expression: exp.Expression) -> None:
        if not isinstance(expression, exp.Select):
            raise QueryValidationError("Only SELECT statements are allowed")
        if expression.args.get("into") is not None:
            raise QueryValidationError("SELECT INTO is not allowed")
        mutating_nodes = self._mutating_node_types()
        if mutating_nodes and any(expression.find_all(*mutating_nodes)):
            raise QueryValidationError("Mutating statements are not allowed")

    def _extract_table_names(self, expression: exp.Expression) -> set[str]:
        scoped_names = self._scoped_expression_names(expression)
        table_names = {
            self._normalize_table(table)
            for table in expression.find_all(exp.Table)
            if self._normalize_table(table) not in scoped_names
        }
        if not table_names:
            raise QueryValidationError("Query must reference at least one allowed table")
        return table_names

    def _reject_disallowed_tables(self, table_names: set[str]) -> None:
        disallowed = sorted(
            table for table in table_names if table not in self._policy.allowed_tables
        )
        if disallowed:
            raise TableAccessError(f"Tables are not allowed: {', '.join(disallowed)}")

    def _enforce_limit(self, expression: exp.Expression) -> int:
        current_limit = self._read_limit(expression)
        limit = self.clamp_limit(current_limit)
        expression.set("limit", exp.Limit(expression=exp.Literal.number(limit)))
        return limit

    def _read_limit(self, expression: exp.Expression) -> int | None:
        limit = expression.args.get("limit")
        if limit is None:
            return None
        limit_expression = limit.args.get("expression")
        if isinstance(limit_expression, exp.Literal) and limit_expression.is_number:
            return int(limit_expression.this)
        raise QueryValidationError("LIMIT must be a numeric literal")

    def _normalize_table(self, table: exp.Table) -> str:
        parts = [part.name for part in table.parts]
        return normalize_table_name(".".join(parts))

    def _scoped_expression_names(self, expression: exp.Expression) -> set[str]:
        return {
            normalize_table_name(cte.alias) for cte in expression.find_all(exp.CTE) if cte.alias
        }

    def _mutating_node_types(self) -> tuple[type[exp.Expression], ...]:
        names = ("Insert", "Update", "Delete", "Drop", "Create", "Alter", "Truncate", "Command")
        return tuple(node for name in names if isinstance((node := getattr(exp, name, None)), type))
