"""Runtime configuration, all overridable via environment variables."""
import os

# Database: SQLite by default so the project runs anywhere with zero setup.
# For PostgreSQL + pgvector, use docker-compose.yml, which sets DATABASE_URL.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./sentinelrag.db")

JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

# Embedder: "hash" (deterministic, offline) or "openai" (OpenAI-compatible API).
EMBEDDER_TYPE = os.getenv("EMBEDDER_TYPE", "hash")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

# LLM: when LLM_API_KEY is unset, a built-in extractive fallback answers from
# the retrieved chunks, so the whole pipeline works offline.
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")

EMBEDDING_DIM = 384
CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
