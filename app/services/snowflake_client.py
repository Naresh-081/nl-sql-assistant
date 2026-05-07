"""
SnowflakeClient — async-compatible Snowflake query executor.

snowflake-connector-python is synchronous, so we run queries in a
ThreadPoolExecutor to keep the FastAPI event loop unblocked.
The connection is created lazily on first use.
"""
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import snowflake.connector
from snowflake.connector import DictCursor

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="snowflake")


class SnowflakeClient:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._conn: snowflake.connector.SnowflakeConnection | None = None

    # ── Connection management ─────────────────────────────────────────────────

    def _connect(self) -> snowflake.connector.SnowflakeConnection:
        s = self._settings
        logger.info("connecting_to_snowflake", account=s.snowflake_account)
        return snowflake.connector.connect(
            account=s.snowflake_account,
            user=s.snowflake_user,
            password=s.snowflake_password,
            database=s.snowflake_database,
            schema=s.snowflake_schema,
            warehouse=s.snowflake_warehouse,
            role=s.snowflake_role,
            session_parameters={"QUERY_TAG": "nl-sql-assistant"},
        )

    def _get_conn(self) -> snowflake.connector.SnowflakeConnection:
        if self._conn is None or self._conn.is_closed():
            self._conn = self._connect()
        return self._conn

    # ── Query execution ───────────────────────────────────────────────────────

    def _execute_sync(
        self, sql: str, max_rows: int
    ) -> tuple[list[dict[str, Any]], float]:
        conn = self._get_conn()
        start = time.perf_counter()
        with conn.cursor(DictCursor) as cur:
            cur.execute(sql)
            rows = cur.fetchmany(max_rows)
        elapsed_ms = (time.perf_counter() - start) * 1000
        return [dict(row) for row in rows], elapsed_ms

    async def execute_query(
        self, sql: str, max_rows: int = 100
    ) -> tuple[list[dict[str, Any]], float]:
        """Run `sql` on Snowflake without blocking the event loop."""
        logger.info("executing_query", max_rows=max_rows)
        loop = asyncio.get_event_loop()
        try:
            results, elapsed_ms = await loop.run_in_executor(
                _executor, self._execute_sync, sql, max_rows
            )
            logger.info("query_complete", row_count=len(results),
                        elapsed_ms=round(elapsed_ms, 1))
            return results, elapsed_ms
        except Exception as exc:
            logger.error("snowflake_error", error=str(exc))
            raise

    # ── Health / cleanup ──────────────────────────────────────────────────────

    def ping(self) -> bool:
        try:
            with self._get_conn().cursor() as cur:
                cur.execute("SELECT 1")
            return True
        except Exception:
            return False

    def close(self) -> None:
        if self._conn and not self._conn.is_closed():
            self._conn.close()
            self._conn = None
            logger.info("snowflake_connection_closed")
