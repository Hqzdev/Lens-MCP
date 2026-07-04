from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TableColumn:
    name: str
    data_type: str
    is_nullable: bool
    default: str | None
    ordinal_position: int


@dataclass(frozen=True)
class QueryResult:
    rows: list[dict[str, Any]]
    row_count: int
    limit: int | None


@dataclass(frozen=True)
class ValidatedQuery:
    sql: str
    tables: frozenset[str]
    limit: int | None
