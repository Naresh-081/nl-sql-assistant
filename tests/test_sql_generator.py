"""
Unit tests for SQLGeneratorService.

Mocks the LangChain chain so no real LLM calls are made.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.fixture
def embedding_service():
    svc = MagicMock()
    svc.retrieve_context.return_value = "Table: CUSTOMERS\n  - CUSTOMER_ID (NUMBER)"
    return svc


async def _make_service(embedding_service):
    with patch("app.services.sql_generator.ChatOpenAI"):
        from app.services.sql_generator import SQLGeneratorService
        svc = SQLGeneratorService(embedding_service)
        return svc


# ── generate_sql ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_generate_sql_returns_clean_sql(embedding_service):
    svc = await _make_service(embedding_service)
    svc.chain = AsyncMock(
        return_value="  SELECT COUNT(*) FROM ECOMMERCE_DB.PUBLIC.CUSTOMERS  "
    )
    result = await svc.generate_sql("How many customers?")
    assert result == "SELECT COUNT(*) FROM ECOMMERCE_DB.PUBLIC.CUSTOMERS"


@pytest.mark.asyncio
async def test_generate_sql_raises_on_unable(embedding_service):
    svc = await _make_service(embedding_service)
    svc.chain = AsyncMock(return_value="UNABLE_TO_GENERATE")
    with pytest.raises(ValueError, match="could not map this question"):
        await svc.generate_sql("What is the stock price of Apple?")


@pytest.mark.asyncio
async def test_generate_sql_calls_retrieve_context(embedding_service):
    svc = await _make_service(embedding_service)
    svc.chain = AsyncMock(return_value="SELECT 1")
    await svc.generate_sql("Show me top customers")
    embedding_service.retrieve_context.assert_called_once_with("Show me top customers")


@pytest.mark.asyncio
async def test_generate_sql_strips_whitespace(embedding_service):
    svc = await _make_service(embedding_service)
    svc.chain = AsyncMock(return_value="\n\nSELECT 1\n\n")
    result = await svc.generate_sql("Any question")
    assert result == "SELECT 1"


# ── sanitize_sql (helper used by route) ──────────────────────────────────────

def test_sanitize_sql_allows_select():
    from app.utils.helpers import sanitize_sql
    sql = "SELECT * FROM CUSTOMERS"
    assert sanitize_sql(sql) == sql


def test_sanitize_sql_blocks_drop():
    from app.utils.helpers import sanitize_sql
    with pytest.raises(ValueError, match="DROP"):
        sanitize_sql("DROP TABLE CUSTOMERS")


def test_sanitize_sql_blocks_insert():
    from app.utils.helpers import sanitize_sql
    with pytest.raises(ValueError, match="INSERT"):
        sanitize_sql("INSERT INTO CUSTOMERS VALUES (1, 'test')")


def test_sanitize_sql_blocks_delete():
    from app.utils.helpers import sanitize_sql
    with pytest.raises(ValueError, match="DELETE"):
        sanitize_sql("DELETE FROM CUSTOMERS WHERE 1=1")


def test_sanitize_sql_case_insensitive():
    from app.utils.helpers import sanitize_sql
    with pytest.raises(ValueError):
        sanitize_sql("drop table customers")
