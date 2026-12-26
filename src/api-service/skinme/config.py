"""Runtime configuration.

One variable, SKINME_ENV, picks a profile of backends:

    local       file backends (Chroma, SQLite, a user-data URI). Used on a laptop
                and for the Cloud Run demo; the two differ only in USER_DATA_URI.
    production  GCP managed backends (RAG Engine, Cloud SQL, Vertex AI). Optional.

Every backend can be overridden on its own, e.g. KNOWLEDGE_BACKEND=rag_engine.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("SKINME_DATA_DIR", SERVICE_ROOT / "data"))

_PROFILES = {
    "local": {
        "llm_backend": "api_key",
        "knowledge_backend": "chroma",
        "product_backend": "sqlite",
        "user_data_uri": f"file://{DATA_DIR / 'users'}",
    },
    "production": {
        "llm_backend": "vertex",
        "knowledge_backend": "rag_engine",
        "product_backend": "postgres",
        "user_data_uri": "",  # must be set to a gs:// URI
    },
}


def _load_dotenv() -> None:
    """Read SERVICE_ROOT/.env into os.environ without overriding real env vars."""
    env_file = SERVICE_ROOT / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    env: str
    llm_backend: str
    knowledge_backend: str
    product_backend: str
    user_data_uri: str
    gemini_api_key: str | None
    gcp_project: str | None
    gcp_location: str
    chat_model: str
    vision_model: str
    embedding_model: str
    embedding_dim: int
    chroma_dir: Path
    chroma_collection: str
    products_db: Path
    rag_corpus: str | None
    max_tool_calls: int


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_dotenv()
    env = os.getenv("SKINME_ENV", "local")
    if env not in _PROFILES:
        raise ValueError(f"SKINME_ENV must be one of {sorted(_PROFILES)}, got {env!r}")
    profile = _PROFILES[env]

    def pick(name: str) -> str:
        return os.getenv(name.upper(), profile[name])

    return Settings(
        env=env,
        llm_backend=pick("llm_backend"),
        knowledge_backend=pick("knowledge_backend"),
        product_backend=pick("product_backend"),
        user_data_uri=pick("user_data_uri"),
        gemini_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"),
        gcp_project=os.getenv("GCP_PROJECT") or os.getenv("GOOGLE_CLOUD_PROJECT"),
        gcp_location=os.getenv("GCP_LOCATION", "us-central1"),
        # Gemini 3 models want their default temperature (1.0), so no call sets one.
        chat_model=os.getenv("CHAT_MODEL", "gemini-3.5-flash"),
        vision_model=os.getenv("VISION_MODEL", "gemini-3.5-flash"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
        embedding_dim=int(os.getenv("EMBEDDING_DIM", "768")),
        chroma_dir=Path(os.getenv("CHROMA_DIR", DATA_DIR / "chroma")),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "derm_knowledge"),
        products_db=Path(os.getenv("PRODUCTS_DB", DATA_DIR / "products.db")),
        rag_corpus=os.getenv("RAG_CORPUS"),
        max_tool_calls=int(os.getenv("MAX_TOOL_CALLS", "8")),
    )
