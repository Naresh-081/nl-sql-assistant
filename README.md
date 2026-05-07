# NL-to-SQL Data Assistant

> Ask your Snowflake database questions in plain English — get back SQL-powered answers instantly.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangChain](https://img.shields.io/badge/LangChain-0.2-1C3C3C)](https://langchain.com)
[![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-412991?logo=openai&logoColor=white)](https://openai.com)
[![Snowflake](https://img.shields.io/badge/Snowflake-Ready-29B5E8?logo=snowflake&logoColor=white)](https://snowflake.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## What It Does

This project solves a real problem: **business users can't query databases, and engineers are the bottleneck.**

You send a REST request like:

```json
{ "question": "Which 5 products had the most orders last month?" }
```

And you get back:

```json
{
  "question": "Which 5 products had the most orders last month?",
  "sql": "SELECT p.PRODUCT_NAME, SUM(oi.QUANTITY) AS total_sold FROM ECOMMERCE_DB.PUBLIC.ORDER_ITEMS oi JOIN ECOMMERCE_DB.PUBLIC.PRODUCTS p ON oi.PRODUCT_ID = p.PRODUCT_ID JOIN ECOMMERCE_DB.PUBLIC.ORDERS o ON oi.ORDER_ID = o.ORDER_ID WHERE DATE_TRUNC('month', o.ORDER_DATE) = DATE_TRUNC('month', DATEADD(month, -1, CURRENT_DATE())) GROUP BY p.PRODUCT_NAME ORDER BY total_sold DESC LIMIT 5",
  "results": [
    { "PRODUCT_NAME": "Wireless Headphones", "TOTAL_SOLD": 842 },
    { "PRODUCT_NAME": "USB-C Hub", "TOTAL_SOLD": 731 }
  ],
  "row_count": 5,
  "execution_time_ms": 214.7
}
```

---

## How It Works — The Architecture

```
 User Question (natural language)
        │
        ▼
 ┌──────────────────┐
 │  FastAPI REST    │  POST /api/v1/query
 │  (app/main.py)   │
 └────────┬─────────┘
          │
          ▼
 ┌──────────────────────────────────┐
 │  Step 1 — RAG (FAISS)           │  "Which tables are relevant?"
 │  app/services/embedding.py      │
 │                                  │  Embeds your question with OpenAI,
 │  schema_metadata.json ──embed──▶ │  does similarity search over pre-built
 │  FAISS index (binary file)      │  table/column description vectors,
 └────────┬─────────────────────────┘  returns top-4 matching table docs
          │  schema context (text)
          ▼
 ┌──────────────────────────────────┐
 │  Step 2 — NL→SQL (LangChain)   │  "Write SQL for this question"
 │  app/services/sql_generator.py  │
 │                                  │  Sends question + schema context to
 │  ChatOpenAI (GPT-4o, temp=0)   │  GPT-4o using a strict system prompt
 └────────┬─────────────────────────┘  Returns raw Snowflake SQL
          │  generated SQL
          ▼
 ┌──────────────────────────────────┐
 │  Step 3 — Safety guardrail      │  sanitize_sql() blocks INSERT/DROP/etc
 │  app/utils/helpers.py           │
 └────────┬─────────────────────────┘
          │  validated SQL
          ▼
 ┌──────────────────────────────────┐
 │  Step 4 — Snowflake (async)     │  Runs in ThreadPoolExecutor,
 │  app/services/snowflake_client  │  non-blocking for FastAPI event loop
 └──────────────────────────────────┘
          │  rows + elapsed_ms
          ▼
 JSON response to caller
```

**Why RAG instead of sending all schema to the LLM every time?**
If your database has 200 tables, sending every table definition in every prompt costs a lot of tokens and confuses the model. RAG retrieves only the 3–5 relevant tables based on semantic similarity, keeping prompts lean and accurate.

---

## Quick Start

### Prerequisites

- Python 3.11+
- An [OpenAI API key](https://platform.openai.com/api-keys)
- A Snowflake account (free trial works)

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/nl-sql-assistant.git
cd nl-sql-assistant
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Open .env and fill in your OpenAI key and Snowflake credentials
```

### 3. Build the FAISS schema index

This is a one-time step. It reads `data/schema_metadata.json`, embeds every
table description, and saves a binary FAISS index.

```bash
python scripts/build_index.py
```

### 4. Start the API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Visit **http://localhost:8000/docs** for interactive Swagger UI.

### 5. Ask a question

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"question": "How many customers signed up this month?"}'
```

---

## API Reference

### `POST /api/v1/query`

| Field | Type | Required | Description |
|---|---|---|---|
| `question` | string | Yes | Natural language question (5–1000 chars) |
| `max_rows` | integer | No | Max rows returned (1–1000, default: 100) |

**Response:**

```json
{
  "question": "string",
  "sql": "string",
  "results": [{}],
  "row_count": 0,
  "execution_time_ms": 0.0,
  "timestamp": "ISO-8601"
}
```

### `GET /api/v1/health`

Returns service readiness: FAISS index state + Snowflake connectivity.

### `GET /docs`

Interactive Swagger UI with live request testing.

---

## Configuration Reference

| Variable | Default | Description |
|---|---|---|
| `OPENAI_API_KEY` | — | Your OpenAI API key (**required**) |
| `LLM_MODEL` | `gpt-4o` | Model for SQL generation |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Model for schema embeddings |
| `SNOWFLAKE_ACCOUNT` | — | `orgname-accountname` format (**required**) |
| `SNOWFLAKE_USER` | — | Snowflake username (**required**) |
| `SNOWFLAKE_PASSWORD` | — | Snowflake password (**required**) |
| `SNOWFLAKE_DATABASE` | — | Target database (**required**) |
| `SNOWFLAKE_SCHEMA` | — | Target schema (**required**) |
| `SNOWFLAKE_WAREHOUSE` | — | Compute warehouse (**required**) |
| `SNOWFLAKE_ROLE` | `PUBLIC` | Snowflake role |
| `FAISS_INDEX_PATH` | `./faiss_index` | Where the FAISS binary index is stored |
| `MAX_QUERY_ROWS` | `1000` | Hard cap on rows returned |
| `LOG_LEVEL` | `INFO` | Python log level |

---

## Project Structure

```
├── app/
│   ├── api/
│   │   └── routes/
│   │       └── query.py          # POST /query and GET /health endpoints
│   ├── core/
│   │   ├── config.py             # Pydantic settings — reads from .env
│   │   └── logging.py            # Structured JSON logging (structlog)
│   ├── models/
│   │   └── schemas.py            # Pydantic request/response models
│   ├── services/
│   │   ├── embedding.py          # FAISS index builder + schema retriever
│   │   ├── sql_generator.py      # LangChain LCEL chain: NL → SQL
│   │   └── snowflake_client.py   # Async Snowflake query executor
│   ├── utils/
│   │   └── helpers.py            # SQL safety guardrail
│   └── main.py                   # FastAPI app + startup/shutdown lifecycle
├── data/
│   └── schema_metadata.json      # Your database schema definitions (edit this)
├── scripts/
│   └── build_index.py            # One-time FAISS index builder
├── tests/
│   ├── conftest.py               # Fixtures and mock credentials
│   ├── test_api.py               # Endpoint integration tests
│   ├── test_embedding.py         # Embedding service unit tests
│   └── test_sql_generator.py     # SQL generator + safety guardrail tests
├── .env.example                  # Environment variable template
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## Adapting to Your Own Schema

1. Edit `data/schema_metadata.json` — add your real tables, columns, and descriptions
2. Update `.env` with your `SNOWFLAKE_DATABASE` and `SNOWFLAKE_SCHEMA`
3. Rebuild the FAISS index:
   ```bash
   python scripts/build_index.py
   ```
4. Restart the API — it picks up the new index on startup

**Tip:** The more descriptive your column descriptions in the JSON, the more accurate the SQL generation.

---

## Running Tests

No credentials required — all external calls are mocked.

```bash
pytest tests/ -v
```

---

## Docker

```bash
# 1. Build the FAISS index first (needs .env with real creds)
python scripts/build_index.py

# 2. Start the container
docker-compose up --build
```

The FAISS index folder is volume-mounted so it persists across container restarts.

---

## Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| API | FastAPI | REST endpoints, validation, async |
| LLM orchestration | LangChain (LCEL) | Chain: prompt → model → parser |
| Language model | OpenAI GPT-4o | SQL generation |
| Embeddings | OpenAI text-embedding-3-small | Schema vectorization |
| Vector store | FAISS (CPU) | Semantic schema retrieval |
| Data warehouse | Snowflake | Query execution |
| Data validation | Pydantic v2 | Request/response contracts |
| Logging | structlog | Structured JSON logs |
| Testing | pytest + pytest-asyncio | Async test suite |

---

## License

MIT — use this project freely for your own work.
