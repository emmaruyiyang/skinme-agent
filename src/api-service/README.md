# SkinMe API (v2)

One Gemini function-calling agent with 9 tools, behind the same HTTP endpoints as v1.

```
skinme/
  app.py         FastAPI endpoints (v1 contract + /analyze-photo)
  agent.py       the agent: system prompt, tools, in-memory sessions
  config.py      SKINME_ENV profiles and per-backend overrides
  llm.py         Gemini client (API key or Vertex), embeddings, JSON calls
  context.py     per-request user, photo and weather for the tools
  tools/         search_derm_knowledge, search_products, get_user_profile, update_user_profile,
                 get_context, compare_skin_photos, analyze_skin_photo, find_dupes
  stores/        knowledge (Chroma | RAG Engine), products (SQLite | Postgres),
                 blob (user data: file:// | gs://), ingredients (shared exclusion + scoring)
  users/         accounts, profiles, chat logs, calendar, photos
scripts/         build_products_db.py, build_knowledge_index.py
tests/           contract and API tests on the local profile (no network)
```

## Environments

| | `SKINME_ENV=local` (default) | `SKINME_ENV=production` (milestone 7) |
|---|---|---|
| LLM | Gemini API key (`GEMINI_API_KEY`) | Vertex AI |
| Knowledge | Chroma in `data/chroma` | RAG Engine (`RAG_CORPUS`) |
| Products | SQLite `data/products.db` | Cloud SQL Postgres |
| User data | `USER_DATA_URI` = `file://…` or `gs://bucket/prefix` | `gs://…` |

Any backend can be overridden alone: `KNOWLEDGE_BACKEND`, `PRODUCT_BACKEND`, `LLM_BACKEND`, `USER_DATA_URI`.
The Cloud Run demo is the `local` profile with `USER_DATA_URI=gs://…`: the read-only Chroma index and
SQLite file are baked into the image; writable user data never lives in the container.

## Run locally

```bash
uv sync --extra test --extra build
echo "GEMINI_API_KEY=..." > .env            # never commit
uv run python scripts/build_products_db.py data/raw/ewg_product_structured.jsonl
uv run python scripts/build_knowledge_index.py data/raw/corpus
uv run uvicorn skinme.app:app --reload --port 8080
uv run pytest
```

`data/` is git-ignored: the product export and the course corpus are not redistributable.
