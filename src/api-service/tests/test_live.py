"""Real Gemini calls on the local profile. Run with: uv run pytest -m live"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.live


def test_agent_uses_tools_and_respects_allergy():
    from skinme.agent import Agent

    a = Agent()
    r = a.run(
        "My skin is dry and I'm allergic to fragrance. Recommend a ceramide moisturizer.",
        session_id="live1",
        email="live@example.com",
    )
    assert "search_products" in r["tools_used"]
    assert "update_user_profile" in r["tools_used"]
    assert "Test Scented Cream" not in r["response"]
    r2 = a.run("What did I tell you I'm allergic to?", session_id="live1", email="live@example.com")
    assert "fragrance" in r2["response"].lower()


def test_find_dupes_via_agent():
    from skinme.agent import Agent

    r = Agent().run("Is there a dupe for Brand A Test Barrier Cream?", session_id="live2")
    assert "find_dupes" in r["tools_used"] and "Barrier Lotion" in r["response"]


@pytest.mark.skipif(not os.environ.get("SKINME_TEST_FACE"), reason="set SKINME_TEST_FACE to a face photo path")
def test_photo_report_schema():
    from skinme.tools.photos import analyze_photo_bytes

    img = Path(os.environ["SKINME_TEST_FACE"]).read_bytes()
    rep = analyze_photo_bytes(img, "image/jpeg")
    for k in ("dark_circles", "closed_comedones", "oiliness"):
        assert 0 <= rep[k]["severity"] <= 3


def test_search_web_finds_a_price_with_sources():
    from skinme.tools.web import search_web

    out = search_web("CeraVe PM Facial Moisturizing Lotion 3 oz price")
    assert out.get("error") is None, out
    assert "$" in out["answer"] and out["sources"], out
