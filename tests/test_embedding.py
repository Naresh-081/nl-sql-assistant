"""
Unit tests for SchemaEmbeddingService.

Tests the pure logic (table formatting, is_loaded state) without hitting
the OpenAI API or the filesystem.
"""
import pytest
from unittest.mock import MagicMock, patch


# ── _format_table ─────────────────────────────────────────────────────────────

def test_format_table_includes_table_name():
    from app.services.embedding import SchemaEmbeddingService
    table = {
        "name": "ORDERS",
        "description": "All customer orders",
        "columns": [
            {"name": "ORDER_ID", "type": "NUMBER", "nullable": False, "description": "PK"},
        ],
    }
    result = SchemaEmbeddingService._format_table(table)
    assert "Table: ORDERS" in result
    assert "All customer orders" in result


def test_format_table_marks_not_null():
    from app.services.embedding import SchemaEmbeddingService
    table = {
        "name": "T",
        "columns": [
            {"name": "ID", "type": "NUMBER", "nullable": False, "description": ""},
            {"name": "NOTE", "type": "VARCHAR", "nullable": True, "description": ""},
        ],
    }
    result = SchemaEmbeddingService._format_table(table)
    assert "NOT NULL" in result
    assert "nullable" in result


def test_format_table_includes_sample_queries():
    from app.services.embedding import SchemaEmbeddingService
    table = {
        "name": "T",
        "columns": [],
        "sample_queries": ["SELECT COUNT(*) FROM T"],
    }
    result = SchemaEmbeddingService._format_table(table)
    assert "SELECT COUNT(*)" in result


def test_format_table_no_description_fallback():
    from app.services.embedding import SchemaEmbeddingService
    table = {"name": "T", "columns": []}
    result = SchemaEmbeddingService._format_table(table)
    assert "No description available" in result


# ── is_loaded ─────────────────────────────────────────────────────────────────

def test_is_loaded_false_on_init():
    with patch("app.services.embedding.OpenAIEmbeddings"):
        from app.services.embedding import SchemaEmbeddingService
        svc = SchemaEmbeddingService()
        assert svc.is_loaded() is False


def test_is_loaded_true_after_store_set():
    with patch("app.services.embedding.OpenAIEmbeddings"):
        from app.services.embedding import SchemaEmbeddingService
        svc = SchemaEmbeddingService()
        svc._store = MagicMock()  # simulate a loaded index
        assert svc.is_loaded() is True


# ── retrieve_context errors ───────────────────────────────────────────────────

def test_retrieve_context_raises_when_not_loaded():
    with patch("app.services.embedding.OpenAIEmbeddings"):
        from app.services.embedding import SchemaEmbeddingService
        svc = SchemaEmbeddingService()
        with pytest.raises(RuntimeError, match="FAISS index not loaded"):
            svc.retrieve_context("How many orders?")
