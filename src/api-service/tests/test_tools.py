from __future__ import annotations

from skinme.tools import find_dupes, get_context, get_user_profile, search_products, update_user_profile


def test_profile_roundtrip(ctx):
    assert get_user_profile()["allergies"] == []
    r = update_user_profile(skin_type="Oily", add_allergies=["Fragrance"], add_goals=["fewer closed comedones"])
    assert "skin_type=oily" in r["saved"]
    p = get_user_profile()
    assert p["skin_type"] == "oily" and p["allergies"] == ["fragrance"]


def test_profile_ignores_unknown_skin_type(ctx):
    assert update_user_profile(skin_type="glowing")["saved"] == []


def test_anonymous_user_saves_nothing(ctx):
    ctx.email = None
    assert update_user_profile(add_allergies=["x"])["logged_in"] is False
    assert get_user_profile()["logged_in"] is False


def test_search_products_always_applies_profile_allergies(ctx):
    update_user_profile(add_allergies=["fragrance"])
    titles = [p["title"] for p in search_products(must_have=["ceramides"], nice_to_have=["niacinamide"])["products"]]
    assert "Test Scented Cream" not in titles  # contains parfum + linalool
    assert titles[0] in {"Test Barrier Cream", "Test Barrier Lotion"}


def test_search_products_category(ctx):
    out = search_products(must_have=["salicylic acid"], category="toner")
    assert [p["title"] for p in out["products"]] == ["Test BHA Toner"]


def test_find_dupes_by_name(ctx):
    out = find_dupes("Brand A Test Barrier Cream")
    assert out["original"]["title"] == "Test Barrier Cream"
    titles = [d["title"] for d in out["dupes"]]
    assert titles[0] == "Test Barrier Lotion"
    assert "Test Eye Gel" not in titles  # different category
    assert "ceramides" in out["dupes"][0]["shared"]


def test_find_dupes_from_ingredient_list(ctx):
    out = find_dupes("Water, Glycerin, Ceramide NP, Niacinamide, Sodium Hyaluronate, Cholesterol")
    assert out["original"] == "custom ingredient list" and out["dupes"]


def test_find_dupes_unknown_product(ctx):
    assert find_dupes("Nonexistent Wonder Cream")["error"]


def test_get_context_formats_weather_and_calendar(ctx):
    from datetime import date

    from skinme.users import calendar

    ctx.weather = {"temperature": 31, "humidity": 80, "uv_index": 9}
    calendar().save_events(ctx.identifier, [{"date": date.today().isoformat(), "title": "Beach volleyball"}])
    out = get_context()
    assert "31" in out["weather"] and "OUTDOOR" in out["calendar"]


def test_sdk_can_convert_every_tool_argument():
    """Gemini sends ints where floats are declared, and lists; the SDK must accept them for every tool."""
    from google.genai import _extra_utils as u

    from skinme.tools import TOOLS

    samples = {
        "search_derm_knowledge": {"query": "x"},
        "search_products": {"must_have": ["a"], "nice_to_have": ["b"], "avoid": ["c"], "category": "serum"},
        "get_user_profile": {},
        "update_user_profile": {"skin_type": "oily", "add_allergies": ["a"], "still_using_product": True},
        "get_context": {},
        "compare_skin_photos": {"max_photos": 4},
        "analyze_skin_photo": {"focus": "dark circles"},
        "find_dupes": {"product": "x", "max_price_usd": 20},
        "search_web": {"query": "x"},
    }
    for f in TOOLS:
        u.convert_argument_from_function(samples[f.__name__], f)


def test_knowledge_search_fails_fast_when_quota_is_used_up(monkeypatch):
    from google.genai import errors

    import skinme.tools.knowledge as tool

    calls = []

    class Store:
        def search(self, query, k=5):
            calls.append(query)
            raise errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})

    monkeypatch.setattr(tool, "get_knowledge_store", lambda: Store())
    out = tool.search_derm_knowledge("retinol")
    assert out["passages"] == [] and "429" in out["error"]
    assert calls == ["retinol"]


def test_embed_does_not_wait_when_retries_is_zero(monkeypatch):
    from google.genai import errors

    import skinme.llm as llm

    class Models:
        def embed_content(self, **kw):
            raise errors.ClientError(429, {"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED"}})

    class Client:
        models = Models()

    def fake_client():
        return Client()

    fake_client.cache_clear = lambda: None  # conftest clears the real lru_cache on teardown
    monkeypatch.setattr(llm, "get_client", fake_client)
    monkeypatch.setattr(llm.time, "sleep", lambda s: (_ for _ in ()).throw(AssertionError("slept")))
    try:
        llm.embed(["x"], task_type="RETRIEVAL_QUERY", retries=0)
    except errors.ClientError as e:
        assert e.code == 429
    else:
        raise AssertionError("expected a 429")


def _fake_web_client(monkeypatch, response=None, error=None):
    import skinme.tools.web as web

    seen = {}

    class Models:
        def generate_content(self, model, contents, config):
            seen.update(model=model, contents=contents, config=config)
            if error:
                raise error
            return response

    class Client:
        models = Models()

    monkeypatch.setattr(web, "get_client", lambda: Client())
    return web, seen


def test_search_web_returns_answer_and_sources(ctx, monkeypatch):
    from google.genai import types

    chunks = [
        types.GroundingChunk(web=types.GroundingChunkWeb(uri=f"https://example.com/{i}", title=f"p{i}"))
        for i in range(8)
    ]
    resp = types.GenerateContentResponse(
        candidates=[
            types.Candidate(
                content=types.Content(role="model", parts=[types.Part(text="$18.99 for 3 oz at Target.")]),
                grounding_metadata=types.GroundingMetadata(grounding_chunks=chunks),
            )
        ]
    )
    web, seen = _fake_web_client(monkeypatch, response=resp)
    out = web.search_web("CeraVe PM price")
    assert out["answer"].startswith("$18.99")
    assert len(out["sources"]) == web.MAX_SOURCES and out["sources"][0] == {
        "title": "p0",
        "url": "https://example.com/0",
    }
    assert seen["config"].tools[0].google_search is not None and "CeraVe PM price" in seen["contents"]


def test_search_web_without_sources_is_marked_unverified(ctx, monkeypatch):
    from google.genai import types

    resp = types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=[types.Part(text="Not sure.")]))]
    )
    web, _ = _fake_web_client(monkeypatch, response=resp)
    out = web.search_web("x")
    assert out["sources"] == [] and "unverified" in out["note"]


def test_search_web_reports_quota_errors(ctx, monkeypatch):
    from google.genai import errors

    web, _ = _fake_web_client(monkeypatch, error=errors.ClientError(429, {"error": {"code": 429, "message": "q"}}))
    out = web.search_web("x")
    assert out["sources"] == [] and "429" in out["error"]


def test_traced_tools_declare_exactly_like_the_plain_functions():
    from google.genai import types

    from skinme.tools import _FUNCTIONS, TOOLS

    for plain, wrapped in zip(_FUNCTIONS, TOOLS):
        a = types.FunctionDeclaration.from_callable_with_api_option(callable=plain)
        b = types.FunctionDeclaration.from_callable_with_api_option(callable=wrapped)
        assert a == b, plain.__name__


def test_traced_logs_args_summary_and_errors(ctx):
    import pytest

    from skinme.tools.trace import traced

    def search_derm_knowledge(query: str) -> dict:
        return {"passages": [{"source": "Book, ch. 3, p. 41", "score": 0.71, "text": "..."}]}

    def find_dupes(product: str) -> dict:
        raise ValueError("boom")

    traced(search_derm_knowledge)(query="niacinamide " * 40)
    with pytest.raises(ValueError):
        traced(find_dupes)(product="x")

    ok, bad = ctx.tool_log
    assert ok["name"] == "search_derm_knowledge" and ok["ok"] and len(ok["args"]["query"]) <= 160
    assert ok["summary"] == ["1 passages", "Book, ch. 3, p. 41 (0.71)"] and ok["ms"] >= 0
    assert bad == {
        "name": "find_dupes",
        "args": {"product": "x"},
        "ok": False,
        "summary": ["ValueError: boom"],
        "ms": bad["ms"],
    }


def test_tool_error_results_are_marked_not_ok(ctx):
    from skinme.tools.trace import traced

    def search_web(query: str) -> dict:
        return {"answer": "", "sources": [], "error": "web search unavailable right now (429)"}

    traced(search_web)(query="x")
    assert ctx.tool_log[0]["ok"] is False and ctx.tool_log[0]["summary"][0].startswith("error: web search")


def test_agent_reports_only_this_messages_tool_calls(monkeypatch):
    from skinme.agent import Agent
    from skinme.tools import TOOLS

    search = next(t for t in TOOLS if t.__name__ == "get_user_profile")

    class Chat:
        def send_message(self, parts):
            search()

            class R:
                text = "ok"

            return R()

    a = Agent()
    monkeypatch.setattr(a, "_chat", lambda sid: Chat())
    first = a.run("hi", session_id="s1")
    second = a.run("again", session_id="s1")
    assert [c["name"] for c in first["tool_calls"]] == ["get_user_profile"]
    assert second["tools_used"] == ["get_user_profile"] and len(second["tool_calls"]) == 1
    assert second["tool_calls"][0]["summary"] == ["anonymous: no saved profile"]
