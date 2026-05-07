from fastapi import APIRouter, Depends, HTTPException

from app.core.logging import get_logger
from app.models.schemas import HealthResponse, QueryRequest, QueryResponse
from app.services.embedding import SchemaEmbeddingService
from app.services.snowflake_client import SnowflakeClient
from app.services.sql_generator import SQLGeneratorService
from app.utils.helpers import sanitize_sql

logger = get_logger(__name__)
router = APIRouter()

# Module-level service references — injected at startup via init_services()
_embedding: SchemaEmbeddingService | None = None
_sql_gen: SQLGeneratorService | None = None
_snowflake: SnowflakeClient | None = None


def init_services(
    embedding: SchemaEmbeddingService,
    sql_generator: SQLGeneratorService,
    snowflake: SnowflakeClient,
) -> None:
    """Called once during app startup to wire in service singletons."""
    global _embedding, _sql_gen, _snowflake
    _embedding = embedding
    _sql_gen = sql_generator
    _snowflake = snowflake


# ── Dependency getters ────────────────────────────────────────────────────────

def _require_sql_gen() -> SQLGeneratorService:
    if _sql_gen is None:
        raise HTTPException(status_code=503, detail="SQL generator not ready")
    return _sql_gen


def _require_snowflake() -> SnowflakeClient:
    if _snowflake is None:
        raise HTTPException(status_code=503, detail="Snowflake client not ready")
    return _snowflake


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/query", response_model=QueryResponse, summary="Ask a data question")
async def query(
    req: QueryRequest,
    sql_gen: SQLGeneratorService = Depends(_require_sql_gen),
    snowflake: SnowflakeClient = Depends(_require_snowflake),
) -> QueryResponse:
    """
    Convert a natural language question into SQL, execute it on Snowflake,
    and return the results.
    """
    logger.info("query_request", question=req.question)

    # Step 1 — generate SQL from the question
    try:
        sql = await sql_gen.generate_sql(req.question)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Step 2 — safety guardrail: block any non-SELECT that slipped through
    try:
        sql = sanitize_sql(sql)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Step 3 — execute on Snowflake
    try:
        results, elapsed_ms = await snowflake.execute_query(sql, req.max_rows)
    except Exception as exc:
        logger.error("execution_failed", sql=sql, error=str(exc))
        raise HTTPException(status_code=500, detail=f"Query execution failed: {exc}")

    return QueryResponse(
        question=req.question,
        sql=sql,
        results=results,
        row_count=len(results),
        execution_time_ms=elapsed_ms,
    )


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        faiss_index_loaded=_embedding is not None and _embedding.is_loaded(),
        snowflake_connected=_snowflake is not None and _snowflake.ping(),
    )
