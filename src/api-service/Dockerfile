# syntax=docker/dockerfile:1
# SkinMe v2 API. The read-only knowledge index and product DB are baked in from data/;
# writable user data goes to USER_DATA_URI (gs://... on Cloud Run), never the container.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
RUN useradd -m -u 1000 app
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY skinme/ ./skinme/
COPY data/products.db ./data/products.db
COPY data/chroma/ ./data/chroma/

USER app
ENV SKINME_ENV=local PORT=8080
CMD ["sh", "-c", "uvicorn skinme.app:app --host 0.0.0.0 --port ${PORT}"]
