"""
Shared test fixtures and environment setup.

Env vars are set BEFORE any app module is imported so that pydantic-settings
can read them. No real credentials are needed to run the test suite.
"""
import os

# Fake credentials — must be set before importing app modules
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key-00000000")
os.environ.setdefault("SNOWFLAKE_ACCOUNT", "test-org-test-account")
os.environ.setdefault("SNOWFLAKE_USER", "test_user")
os.environ.setdefault("SNOWFLAKE_PASSWORD", "test_password")
os.environ.setdefault("SNOWFLAKE_DATABASE", "TEST_DB")
os.environ.setdefault("SNOWFLAKE_SCHEMA", "PUBLIC")
os.environ.setdefault("SNOWFLAKE_WAREHOUSE", "TEST_WH")

import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture(autouse=True)
def clear_settings_cache():
    """Prevent lru_cache from carrying state between tests."""
    from app.core.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def mock_embedding_service():
    svc = MagicMock()
    svc.is_loaded.return_value = True
    svc.retrieve_context.return_value = (
        "Table: CUSTOMERS\nDescription: Stores customer info\n"
        "Columns:\n  - CUSTOMER_ID (NUMBER, NOT NULL): Primary key"
    )
    return svc


@pytest.fixture
def mock_sql_generator():
    svc = MagicMock()
    svc.generate_sql = AsyncMock(
        return_value="SELECT COUNT(*) AS cnt FROM ECOMMERCE_DB.PUBLIC.CUSTOMERS"
    )
    return svc


@pytest.fixture
def mock_snowflake_client():
    svc = MagicMock()
    svc.ping.return_value = True
    svc.execute_query = AsyncMock(return_value=([{"CNT": 1500}], 48.3))
    return svc
