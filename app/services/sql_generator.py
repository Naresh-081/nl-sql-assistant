"""
SQLGeneratorService — the NL-to-SQL brain.

Uses LangChain Expression Language (LCEL) to build a chain:
    prompt → ChatOpenAI → StrOutputParser

The system prompt instructs the model to write Snowflake-compatible SELECT
statements only. The user's question + retrieved schema context are injected
at call time, keeping prompt tokens low.
"""
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser
from langchain_openai import ChatOpenAI

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embedding import SchemaEmbeddingService

logger = get_logger(__name__)

_SYSTEM = """You are an expert SQL analyst for Snowflake data warehouses.

Given a natural language question and the relevant database schema below,
write a single valid Snowflake SQL query that answers the question.

RULES — follow every one of them:
1. Output ONLY a raw SQL query. No markdown, no code fences, no explanation.
2. Only use SELECT. Never write INSERT, UPDATE, DELETE, DROP, CREATE, or DDL.
3. Use fully qualified names: DATABASE.SCHEMA.TABLE (e.g. ECOMMERCE_DB.PUBLIC.CUSTOMERS).
4. Use LIMIT to cap results unless the question requests aggregates or totals.
5. Use Snowflake syntax: ILIKE for case-insensitive search, DATE_TRUNC for date bucketing,
   CURRENT_DATE() for today, DATEADD for date arithmetic.
6. If the question cannot be answered with the schema provided, return exactly:
   UNABLE_TO_GENERATE

Schema context:
{schema_context}
"""

_HUMAN = "Question: {question}"


class SQLGeneratorService:
    def __init__(self, embedding_service: SchemaEmbeddingService) -> None:
        settings = get_settings()
        self._embedding = embedding_service
        llm = ChatOpenAI(
            model=settings.llm_model,
            temperature=0,          # deterministic — SQL should not be creative
            openai_api_key=settings.openai_api_key,
        )
        prompt = ChatPromptTemplate.from_messages([
            ("system", _SYSTEM),
            ("human", _HUMAN),
        ])
        self.chain = prompt | llm | StrOutputParser()

    async def generate_sql(self, question: str) -> str:
        schema_context = self._embedding.retrieve_context(question)
        logger.info("generating_sql", question=question,
                    context_chars=len(schema_context))

        sql = await self.chain.ainvoke({
            "schema_context": schema_context,
            "question": question,
        })
        sql = sql.strip()

        if sql == "UNABLE_TO_GENERATE":
            raise ValueError(
                f"The AI could not map this question to the available schema: {question!r}"
            )

        logger.info("sql_generated", sql=sql)
        return sql
