"""Contract tests: every backend of an interface must pass the same checks.

Production backends join these lists in milestone 7 (marked to run only where
their services are reachable).
"""

from __future__ import annotations

import pytest

from skinme.stores.blob import LocalBucket, get_bucket
from skinme.stores.knowledge import ChromaKnowledgeStore
from skinme.stores.products import SqliteProductStore

# ---------- user data (bucket) ----------


def test_local_bucket_roundtrip(tmp_path):
    b = LocalBucket(tmp_path)
    blob = b.blob("user_profiles/amy/profile.json")
    assert not blob.exists()
    blob.upload_from_string('{"a": 1}')
    assert blob.exists() and b.blob("user_profiles/amy/profile.json").download_as_text() == '{"a": 1}'
    b.blob("user_image/amy/x.jpg").upload_from_string(b"\xff\xd8")
    assert [x.name for x in b.list_blobs(prefix="user_image/amy/")] == ["user_image/amy/x.jpg"]
    assert b.blob("user_image/amy/x.jpg").time_created is not None


def test_local_bucket_rejects_path_escape(tmp_path):
    with pytest.raises(ValueError):
        LocalBucket(tmp_path).blob("../etc/passwd")


def test_get_bucket_follows_uri(tmp_path, monkeypatch):
    assert isinstance(get_bucket(), LocalBucket)
    monkeypatch.setenv("USER_DATA_URI", "s3://nope")
    from skinme import config
    from skinme.stores import blob

    config.get_settings.cache_clear()
    blob.get_bucket.cache_clear()
    with pytest.raises(ValueError):
        get_bucket()


# ---------- products ----------


@pytest.fixture(params=["sqlite"])
def product_store(request, products_db):
    return SqliteProductStore(products_db)


def test_build_dedupes_and_skips_bad_lines(product_store):
    assert product_store.count() == 6


def test_candidates_match_any_spelling(product_store):
    titles = {p.title for p in product_store.candidates(["hyaluronic acid"])}
    assert {"Test Barrier Cream", "Test Barrier Lotion", "Test Scented Cream", "Test Eye Gel"} <= titles
    assert "Test Plain Cleanser" not in titles


def test_candidates_filter_category(product_store):
    titles = {p.title for p in product_store.candidates(["niacinamide"], category="toner")}
    assert titles == {"Test BHA Toner"}


def test_find_by_name(product_store):
    hits = product_store.find_by_name("barrier lotion")
    assert hits and hits[0].title == "Test Barrier Lotion"
    assert product_store.get(hits[0].id).brand == "Brand B"
    # reworded by the model: extra words and "by"
    hits = product_store.find_by_name("the Test Barrier Lotion by Brand B moisturizer")
    assert hits and hits[0].title == "Test Barrier Lotion"


# ---------- knowledge ----------


@pytest.fixture
def chroma_store(tmp_path, monkeypatch):
    import chromadb

    vecs = {"retinol": [1.0, 0.0, 0.0], "sunscreen": [0.0, 1.0, 0.0], "acne": [0.0, 0.0, 1.0]}

    def fake_embed(texts, task_type="RETRIEVAL_DOCUMENT", **_):
        return [next(v for k, v in vecs.items() if k in t.lower()) for t in texts]

    monkeypatch.setattr("skinme.llm.embed", fake_embed)
    client = chromadb.PersistentClient(
        path=str(tmp_path / "chroma"), settings=chromadb.Settings(anonymized_telemetry=False)
    )
    col = client.create_collection("derm_knowledge", embedding_function=None, metadata={"hnsw:space": "cosine"})
    docs = ["Retinol speeds cell turnover.", "Sunscreen blocks UV.", "Acne forms in clogged pores."]
    col.add(ids=["1", "2", "3"], documents=docs, embeddings=fake_embed(docs), metadatas=[{"source": "t.pdf"}] * 3)
    return ChromaKnowledgeStore(tmp_path / "chroma", "derm_knowledge")


def test_knowledge_search_returns_best_passage_first(chroma_store):
    hits = chroma_store.search("what does retinol do", k=2)
    assert hits[0].text.startswith("Retinol") and hits[0].source == "t.pdf"
    assert chroma_store.count() == 3


def test_missing_index_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        ChromaKnowledgeStore(tmp_path / "nope", "derm_knowledge")
