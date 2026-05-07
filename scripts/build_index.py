"""
Build the FAISS schema index.

Run this ONCE before starting the API (and again whenever you change
data/schema_metadata.json):

    python scripts/build_index.py

What it does:
  1. Reads every table definition from data/schema_metadata.json
  2. Converts each table + its columns into a text document
  3. Calls OpenAI's embedding API to vectorize each document
  4. Saves a FAISS binary index to the path in FAISS_INDEX_PATH (.env)

The API loads this index at startup via SchemaEmbeddingService.load_index().
"""
import sys
from pathlib import Path

# Allow running from the repo root without installing the package
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv()

from app.core.config import get_settings
from app.core.logging import setup_logging, get_logger
from app.services.embedding import SchemaEmbeddingService


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    logger = get_logger("build_index")

    schema_path = "./data/schema_metadata.json"
    logger.info("starting_index_build", schema=schema_path,
                output=settings.faiss_index_path)

    service = SchemaEmbeddingService()
    service.build_index(schema_path)

    logger.info("done", index_path=settings.faiss_index_path)
    print(f"\nFAISS index saved to: {settings.faiss_index_path}")
    print("You can now start the API with:  uvicorn app.main:app --reload")


if __name__ == "__main__":
    main()
