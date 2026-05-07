"""
FastAPI application entry point.

The lifespan context manager handles startup/shutdown:
  - Startup: load FAISS index, create service singletons, wire into routes
  - Shutdown: close Snowflake connection
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.query import init_services, router as query_router
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.services.embedding import SchemaEmbeddingService
from app.services.snowflake_client import SnowflakeClient
from app.services.sql_generator import SQLGeneratorService

logger = get_logger(__name__)
_snowflake_client: SnowflakeClient | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _snowflake_client
    settings = get_settings()
    setup_logging(settings.log_level)

    logger.info("startup", llm=settings.llm_model, embedding=settings.embedding_model)

    # Build service graph
    embedding_service = SchemaEmbeddingService()
    embedding_service.load_index()           # warns if index missing; won't crash

    sql_generator = SQLGeneratorService(embedding_service)
    _snowflake_client = SnowflakeClient()    # lazy — no TCP connection yet

    init_services(embedding_service, sql_generator, _snowflake_client)
    logger.info("startup_complete")

    yield  # ── application runs ──────────────────────────────────────────────

    logger.info("shutdown")
    if _snowflake_client:
        _snowflake_client.close()


app = FastAPI(
    title="NL-to-SQL Data Assistant",
    description=(
        "Ask your Snowflake database questions in plain English. "
        "Powered by RAG (FAISS), LangChain, and OpenAI."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(query_router, prefix="/api/v1", tags=["Data Query"])


@app.get("/", tags=["Root"])
async def root():
    return {"message": "NL-to-SQL Data Assistant", "docs": "/docs", "health": "/api/v1/health"}
