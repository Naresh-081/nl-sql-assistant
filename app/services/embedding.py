"""
SchemaEmbeddingService — RAG layer.

How it works:
  1. build_index(): reads schema_metadata.json, converts each table definition
     into a text document, embeds them with OpenAI, stores in a FAISS index.
  2. load_index(): loads the saved FAISS index from disk at startup.
  3. retrieve_context(): given a user question, returns the top-K most
     relevant table descriptions so the LLM has the right context.
"""
import json
import os

from langchain.schema import Document
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class SchemaEmbeddingService:
    def __init__(self) -> None:
        settings = get_settings()
        self.embeddings = OpenAIEmbeddings(
            model=settings.embedding_model,
            openai_api_key=settings.openai_api_key,
        )
        self.index_path = settings.faiss_index_path
        self._store: FAISS | None = None

    # ── Public API ────────────────────────────────────────────────────────────

    def load_index(self) -> None:
        """Load a previously built FAISS index from disk."""
        if os.path.exists(self.index_path):
            logger.info("loading_faiss_index", path=self.index_path)
            self._store = FAISS.load_local(
                self.index_path,
                self.embeddings,
                allow_dangerous_deserialization=True,
            )
            logger.info("faiss_index_loaded")
        else:
            logger.warning("faiss_index_not_found", path=self.index_path,
                           hint="Run: python scripts/build_index.py")

    def build_index(self, schema_path: str = "./data/schema_metadata.json") -> None:
        """Embed all table docs and save the FAISS index to disk."""
        logger.info("building_faiss_index", schema_path=schema_path)
        with open(schema_path, encoding="utf-8") as fh:
            schema = json.load(fh)

        documents = [
            Document(
                page_content=self._format_table(table),
                metadata={
                    "table_name": table["name"],
                    "schema": table.get("schema", ""),
                    "database": table.get("database", ""),
                },
            )
            for table in schema["tables"]
        ]

        self._store = FAISS.from_documents(documents, self.embeddings)
        self._store.save_local(self.index_path)
        logger.info("faiss_index_saved", path=self.index_path, doc_count=len(documents))

    def retrieve_context(self, question: str, k: int = 4) -> str:
        """Return top-K table descriptions most relevant to the question."""
        if not self._store:
            raise RuntimeError(
                "FAISS index not loaded. Run `python scripts/build_index.py` first."
            )
        docs = self._store.similarity_search(question, k=k)
        return "\n\n".join(doc.page_content for doc in docs)

    def is_loaded(self) -> bool:
        return self._store is not None

    # ── Private helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _format_table(table: dict) -> str:
        lines = [
            f"Table: {table['name']}",
            f"Description: {table.get('description', 'No description available')}",
            "Columns:",
        ]
        for col in table.get("columns", []):
            nullable = "nullable" if col.get("nullable", True) else "NOT NULL"
            lines.append(
                f"  - {col['name']} ({col['type']}, {nullable}): {col.get('description', '')}"
            )
        if table.get("sample_queries"):
            lines.append("Sample queries:")
            for q in table["sample_queries"]:
                lines.append(f"  - {q}")
        return "\n".join(lines)
