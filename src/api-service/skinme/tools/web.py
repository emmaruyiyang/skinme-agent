"""Web search through Gemini's built-in Google Search grounding.

Gemini 2.5 does not combine Google Search with function calling in one request, so
this tool makes its own grounded call and hands the answer and its sources back to
the agent as an ordinary tool result.
"""

from google.genai import errors, types

from skinme.config import get_settings
from skinme.llm import get_client

MAX_SOURCES = 6

_INSTRUCTIONS = """Search the web and answer briefly and factually, in English.
- For a product: current price in USD with size and retailer, where it is sold, and its full
  ingredient (INCI) list if a page shows it.
- Never guess a price or an ingredient. Say plainly what you could not find."""


def search_web(query: str) -> dict:
    """Search the web (Google) for current facts the product catalog and knowledge base lack.

    Use it for current prices, where to buy something, products that are not in the catalog,
    new launches, and recent news or regulations. Write a specific query, e.g.
    "CeraVe PM Facial Moisturizing Lotion price and ingredients".

    Args:
        query: What to search for.

    Returns:
        answer: a short summary of what the web says.
        sources: up to 6 pages the answer came from, each with title and url.
    """
    try:
        resp = get_client().models.generate_content(
            model=get_settings().chat_model,
            contents=f"{_INSTRUCTIONS}\n\nQuestion: {query}",
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
    except errors.APIError as e:
        return {
            "answer": "",
            "sources": [],
            "error": f"web search unavailable right now ({e.code}). Do not retry this turn, and do not state "
            "prices or availability from memory: tell the user you could not check them.",
        }

    sources = []
    cand = resp.candidates[0] if resp.candidates else None
    meta = cand.grounding_metadata if cand else None
    for chunk in (meta.grounding_chunks or []) if meta else []:
        web = chunk.web
        if web and web.uri and len(sources) < MAX_SOURCES:
            sources.append({"title": web.title or web.domain or "", "url": web.uri})

    out = {"answer": resp.text or "", "sources": sources}
    if not sources:
        out["note"] = "No web pages backed this answer; treat it as unverified."
    return out
