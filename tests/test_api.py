"""
API endpoint tests.

Uses FastAPI's TestClient (synchronous wrapper) with mocked services injected
via init_services(). No real OpenAI calls or Snowflake connections are made.
"""
import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

import app.api.routes.query as query_module
from app.main import app


@pytest.fixture
def client(mock_embedding_service, mock_sql_generator, mock_snowflake_client):
    query_module.init_services(
        mock_embedding_service,
        mock_sql_generator,
        mock_snowflake_client,
    )
    with TestClient(app) as c:
        yield c


# ── Root ──────────────────────────────────────────────────────────────────────

def test_root_returns_200(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "NL-to-SQL" in resp.json()["message"]


# ── Health ────────────────────────────────────────────────────────────────────

def test_health_ok(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["faiss_index_loaded"] is True
    assert body["snowflake_connected"] is True


def test_health_when_index_not_loaded(mock_sql_generator, mock_snowflake_client):
    from unittest.mock import MagicMock
    embedding = MagicMock()
    embedding.is_loaded.return_value = False
    query_module.init_services(embedding, mock_sql_generator, mock_snowflake_client)

    with TestClient(app) as c:
        resp = c.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["faiss_index_loaded"] is False


# ── Query ─────────────────────────────────────────────────────────────────────

def test_query_success(client):
    resp = client.post("/api/v1/query", json={"question": "How many customers do we have?"})
    assert resp.status_code == 200
    body = resp.json()
    assert "sql" in body
    assert "results" in body
    assert body["row_count"] == 1
    assert body["execution_time_ms"] > 0


def test_query_returns_correct_sql(client, mock_sql_generator):
    expected_sql = "SELECT COUNT(*) AS cnt FROM ECOMMERCE_DB.PUBLIC.CUSTOMERS"
    mock_sql_generator.generate_sql = AsyncMock(return_value=expected_sql)

    resp = client.post("/api/v1/query", json={"question": "How many customers do we have?"})
    assert resp.status_code == 200
    assert resp.json()["sql"] == expected_sql


def test_query_question_too_short(client):
    resp = client.post("/api/v1/query", json={"question": "Hi"})
    assert resp.status_code == 422


def test_query_question_missing(client):
    resp = client.post("/api/v1/query", json={})
    assert resp.status_code == 422


def test_query_unable_to_generate(client, mock_sql_generator):
    mock_sql_generator.generate_sql = AsyncMock(
        side_effect=ValueError("Cannot map question to available schema")
    )
    resp = client.post("/api/v1/query", json={"question": "What is the meaning of life?"})
    assert resp.status_code == 422
    assert "Cannot map" in resp.json()["detail"]


def test_query_snowflake_error(client, mock_snowflake_client):
    mock_snowflake_client.execute_query = AsyncMock(
        side_effect=Exception("Connection refused")
    )
    resp = client.post("/api/v1/query", json={"question": "How many orders this month?"})
    assert resp.status_code == 500
    assert "Query execution failed" in resp.json()["detail"]


def test_query_max_rows_respected(client, mock_snowflake_client):
    mock_snowflake_client.execute_query = AsyncMock(return_value=([{"ID": 1}], 10.0))
    resp = client.post("/api/v1/query", json={"question": "Show me customers please", "max_rows": 5})
    assert resp.status_code == 200
    # Verify max_rows was forwarded to the snowflake client
    call_kwargs = mock_snowflake_client.execute_query.call_args
    assert call_kwargs[0][1] == 5 or call_kwargs[1].get("max_rows") == 5
