"""The one place that builds a Gemini client.

LLM_BACKEND=api_key -> Gemini Developer API with GEMINI_API_KEY (local and the Cloud Run demo)
LLM_BACKEND=vertex  -> Vertex AI with application-default credentials (production)
"""

from __future__ import annotations

import time
from functools import lru_cache

from google import genai
from google.genai import errors, types

from skinme.config import get_settings


@lru_cache(maxsize=1)
def get_client() -> genai.Client:
    s = get_settings()
    if s.llm_backend == "vertex":
        return genai.Client(vertexai=True, project=s.gcp_project, location=s.gcp_location)
    if s.llm_backend == "api_key":
        if not s.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set (put it in src/api-service/.env or the environment)")
        return genai.Client(api_key=s.gemini_api_key)
    raise ValueError(f"unknown LLM_BACKEND {s.llm_backend!r}")


def embed(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT", retries: int = 5) -> list[list[float]]:
    """Embed texts with the configured embedding model (batched, 100 per call).

    On a rate limit (429) it waits and tries again, up to `retries` times. Pass
    retries=0 on a user request, which should fail fast rather than wait.
    """
    s = get_settings()
    client = get_client()
    out: list[list[float]] = []
    for i in range(0, len(texts), 100):
        for attempt in range(retries + 1):
            try:
                resp = client.models.embed_content(
                    model=s.embedding_model,
                    contents=texts[i : i + 100],
                    config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=s.embedding_dim),
                )
                break
            except errors.APIError as e:
                if e.code != 429 or attempt == retries:  # only rate limits are worth waiting out
                    raise
                time.sleep(10 * 2**attempt)
        out.extend(e.values for e in resp.embeddings)
    return out


def generate_json(prompt: list, schema: dict, model: str | None = None) -> dict:
    """One structured call: returns the parsed JSON object that matches `schema`."""
    import json

    s = get_settings()
    resp = get_client().models.generate_content(
        model=model or s.vision_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
        ),
    )
    return json.loads(resp.text)
