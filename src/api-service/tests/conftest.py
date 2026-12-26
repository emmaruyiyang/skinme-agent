"""Every test runs on the `local` profile with temp directories: no network, no GCP, no real key."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT))


def _clear_caches():
    from skinme import config, llm
    from skinme.stores import blob, knowledge, products
    import skinme.users as users

    for fn in (
        config.get_settings,
        llm.get_client,
        blob.get_bucket,
        knowledge.get_knowledge_store,
        products.get_product_store,
        users.auth,
        users.profiles,
        users.chat_log,
        users.calendar,
        users.photos,
    ):
        fn.cache_clear()


@pytest.fixture(scope="session")
def products_db(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("db") / "products.db"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/build_products_db.py"),
            str(FIXTURES / "products.jsonl"),
            "--out",
            str(out),
        ],
        check=True,
        capture_output=True,
    )
    return out


def _real_key() -> str | None:
    import os

    from skinme.config import _load_dotenv

    _load_dotenv()
    return os.environ.get("GEMINI_API_KEY")


REAL_KEY = _real_key()


@pytest.fixture(autouse=True)
def local_env(request, tmp_path, monkeypatch, products_db):
    monkeypatch.setenv("SKINME_ENV", "local")
    monkeypatch.setenv("USER_DATA_URI", f"file://{tmp_path / 'users'}")
    monkeypatch.setenv("PRODUCTS_DB", str(products_db))
    monkeypatch.setenv("CHROMA_DIR", str(tmp_path / "chroma"))
    live = request.node.get_closest_marker("live") is not None
    if live and not REAL_KEY:
        pytest.skip("live test: set GEMINI_API_KEY in .env")
    monkeypatch.setenv("GEMINI_API_KEY", REAL_KEY if live else "test-key")
    for var in ("KNOWLEDGE_BACKEND", "PRODUCT_BACKEND", "LLM_BACKEND"):
        monkeypatch.delenv(var, raising=False)
    _clear_caches()
    yield
    _clear_caches()


@pytest.fixture
def ctx():
    """A request context for a logged-in user."""
    from skinme.context import RequestContext, reset_context, set_context

    c = RequestContext(session_id="s1", email="amy@example.com")
    token = set_context(c)
    yield c
    reset_context(token)
