import pytest

from lens_mcp.errors import QueryValidationError, TableAccessError
from lens_mcp.security import SecurityPolicy, SqlSecurityValidator


@pytest.fixture
def validator() -> SqlSecurityValidator:
    return SqlSecurityValidator(
        SecurityPolicy(
            allowed_tables=frozenset({"public.customers", "public.orders"}),
            default_row_limit=100,
            max_row_limit=500,
        )
    )


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM public.customers",
        "UPDATE public.customers SET email = 'x@example.com'",
        "DROP TABLE public.customers",
        "ALTER TABLE public.customers ADD COLUMN deleted_at timestamp",
        "TRUNCATE TABLE public.customers",
        "CREATE TABLE public.events (id int)",
    ],
)
def test_mutating_statements_are_rejected(validator: SqlSecurityValidator, sql: str) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate(sql)


def test_multiple_statements_are_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate("SELECT * FROM public.customers; SELECT * FROM public.orders")


def test_unknown_table_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(TableAccessError):
        validator.validate("SELECT * FROM public.passwords")


def test_unqualified_table_is_rejected_when_policy_requires_schema(
    validator: SqlSecurityValidator,
) -> None:
    with pytest.raises(TableAccessError):
        validator.validate("SELECT * FROM customers")


def test_missing_limit_receives_default_limit(validator: SqlSecurityValidator) -> None:
    query = validator.validate("SELECT * FROM public.customers")

    assert query.limit == 100
    assert "LIMIT 100" in query.sql


def test_excessive_limit_is_capped(validator: SqlSecurityValidator) -> None:
    query = validator.validate("SELECT * FROM public.customers LIMIT 10000")

    assert query.limit == 500
    assert "LIMIT 500" in query.sql


def test_allowed_query_returns_referenced_tables(validator: SqlSecurityValidator) -> None:
    query = validator.validate(
        "SELECT customers.id, orders.total "
        "FROM public.customers "
        "JOIN public.orders ON orders.customer_id = customers.id "
        "LIMIT 50"
    )

    assert query.tables == frozenset({"public.customers", "public.orders"})
    assert query.limit == 50


def test_cte_alias_is_not_treated_as_a_physical_table(
    validator: SqlSecurityValidator,
) -> None:
    query = validator.validate(
        "WITH recent_customers AS ("
        "SELECT * FROM public.customers LIMIT 10"
        ") "
        "SELECT * FROM recent_customers"
    )

    assert query.tables == frozenset({"public.customers"})


def test_subquery_tables_are_validated(validator: SqlSecurityValidator) -> None:
    query = validator.validate(
        "SELECT * FROM public.customers "
        "WHERE EXISTS (SELECT 1 FROM public.orders WHERE orders.customer_id = customers.id)"
    )

    assert query.tables == frozenset({"public.customers", "public.orders"})


def test_subquery_disallowed_table_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(TableAccessError):
        validator.validate(
            "SELECT * FROM public.customers WHERE EXISTS (SELECT 1 FROM public.passwords)"
        )


def test_select_into_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate("SELECT * INTO public.customer_copy FROM public.customers")


def test_queries_without_tables_are_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate("SELECT current_database()")


def test_system_catalog_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(TableAccessError):
        validator.validate("SELECT * FROM pg_catalog.pg_tables")


def test_information_schema_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(TableAccessError):
        validator.validate("SELECT * FROM information_schema.tables")


def test_quoted_identifier_normalization(validator: SqlSecurityValidator) -> None:
    query = validator.validate('SELECT * FROM "public"."customers"')

    assert query.tables == frozenset({"public.customers"})


def test_invalid_sql_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate("SELECT FROM")


def test_non_numeric_limit_is_rejected(validator: SqlSecurityValidator) -> None:
    with pytest.raises(QueryValidationError):
        validator.validate("SELECT * FROM public.customers LIMIT 'ten'")
