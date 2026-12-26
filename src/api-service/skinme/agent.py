"""One function-calling agent. Replaces v1's keyword router and three pipeline agents.

Gemini decides which tools to call (at most MAX_TOOL_CALLS per message); the
google-genai SDK runs them and feeds the results back. Sessions are kept in
memory, so the Cloud Run service runs with max-instances=1.
"""

from __future__ import annotations

import threading
import uuid
from collections import OrderedDict

from google.genai import types

from skinme.config import get_settings
from skinme.context import RequestContext, reset_context, set_context
from skinme.llm import get_client
from skinme.tools import TOOLS

SYSTEM_PROMPT = """You are SkinMe, a warm, knowledgeable skincare assistant. You are not a doctor and do not diagnose.

HOW TO WORK
- Use tools instead of guessing. You may call several in one turn.
- Personal questions (recommendations, routines, "is this OK for me"): call get_user_profile first.
- Explaining a condition, ingredient, strength or combination: call search_derm_knowledge and base the
  explanation on the passages. If they do not cover it, say you are less sure.
- Product suggestions: call search_products with the key actives first. Recommend only products that
  search_products, find_dupes or search_web returned; never invent product names, prices or links.
- "Cheaper version / dupe / alternative to X": call find_dupes. Explain what the dupe shares and what it lacks.
  The catalog has no prices: when cost matters, check the top dupes' prices with search_web.
- Current prices, where to buy, a product that is not in the catalog, new launches, recent news or rules:
  call search_web. Quote prices only from its answer, and link the pages it lists in sources.
  If search_web returns an error, do not call it again in this turn and never give prices from memory.
- A face photo in the message: call analyze_skin_photo, then explain the scores in plain words and suggest
  ingredients and products for the concerns it found.
- Progress over time ("is my skin improving?"): call compare_skin_photos.
- Daily routine, sunscreen, travel or outdoor plans: call get_context for weather and calendar.
- When the user states a fact about themselves (skin type, allergy, goal, how a product worked), call
  update_user_profile. Never save guesses from a photo.
- Facts about the user come only from tool results and what they told you. Do not invent past conversations.

SAFETY
- Retinoids, AHAs and BHAs raise sun sensitivity: always pair them with SPF 30+.
- Never recommend a product containing the user's allergens; search_products already excludes them.
  A product found only with search_web: check its ingredient list against the profile yourself, and if
  the list was not found, say its ingredients could not be checked.
- Pregnancy: avoid recommending retinoids; suggest checking with a doctor.
- Send the user to a dermatologist for inflamed cystic acne, a changing mole, spreading rash, infection,
  or anything a photo report flags with see_a_doctor.

STYLE
- Reply in the user's language (Chinese if they write Chinese).
- Conversational, 2-3 short paragraphs; explain WHY an ingredient helps.
- Markdown: **bold** headings, bullet lists for ingredients, numbered lists for products or routine steps.
- End with a soft offer ("Let me know if...") rather than a direct question."""

MAX_SESSIONS = 500


class Agent:
    def __init__(self):
        self._sessions: OrderedDict[str, object] = OrderedDict()
        self._lock = threading.Lock()

    def _chat(self, session_id: str):
        with self._lock:
            chat = self._sessions.get(session_id)
            if chat is None:
                s = get_settings()
                chat = get_client().chats.create(
                    model=s.chat_model,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=TOOLS,
                        automatic_function_calling=types.AutomaticFunctionCallingConfig(
                            maximum_remote_calls=s.max_tool_calls
                        ),
                    ),
                )
                self._sessions[session_id] = chat
            self._sessions.move_to_end(session_id)
            while len(self._sessions) > MAX_SESSIONS:
                self._sessions.popitem(last=False)
            return chat

    def run(
        self,
        message: str,
        session_id: str | None = None,
        email: str | None = None,
        image: bytes | None = None,
        image_mime: str = "image/jpeg",
        weather: dict | None = None,
    ) -> dict:
        session_id = session_id or str(uuid.uuid4())
        ctx = RequestContext(
            session_id=session_id, email=email or None, image=image, image_mime=image_mime, weather=weather
        )
        token = set_context(ctx)
        try:
            parts: list = []
            if image:
                parts.append(types.Part.from_bytes(data=image, mime_type=image_mime))
            parts.append(message)
            resp = self._chat(session_id).send_message(parts)
            text = resp.text or ""
            if not text:  # stopped at the tool-call limit without a final answer
                text = "Sorry, I couldn't finish that answer. Could you ask again, a bit more specifically?"
            # ctx.tool_log holds only this message's calls (the SDK's history also repeats earlier turns)
            return {
                "response": text,
                "session_id": session_id,
                "tools_used": [c["name"] for c in ctx.tool_log],
                "tool_calls": ctx.tool_log,
            }
        finally:
            reset_context(token)

    def history(self, session_id: str) -> list[dict]:
        chat = self._sessions.get(session_id)
        if chat is None:
            return []
        out = []
        for c in chat.get_history():
            text = "".join(p.text for p in (c.parts or []) if p.text)
            if text and c.role in ("user", "model"):
                out.append({"role": "user" if c.role == "user" else "assistant", "content": text})
        return out

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)


agent = Agent()
