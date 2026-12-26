from skinme.context import current
from skinme.users import calendar, chat_log, profiles
from skinme.users.weather import format_weather_context

_SKIN_TYPES = {"dry", "oily", "combination", "normal", "sensitive"}


def get_user_profile() -> dict:
    """Read the current user's saved skin profile.

    Call it at the start of a personal question (recommendations, routines,
    "is this OK for me"), so you respect their skin type, allergies and goals.

    Returns:
        profile: skin_type, allergies, sensitivities, goals, current_products, avoid_ingredients;
        or logged_in=False for anonymous users.
    """
    ctx = current()
    if not ctx.email:
        return {
            "logged_in": False,
            "note": "Anonymous user: no saved profile. Ask about skin type and allergies if needed.",
        }
    p = profiles().load_profile(ctx.email)
    return {
        "logged_in": True,
        "skin_type": p.get("skin_type"),
        "allergies": p.get("allergies", []),
        "sensitivities": p.get("sensitivities", []),
        "goals": p.get("goals", []),
        "current_products": [
            {k: x.get(k) for k in ("product_name", "feedback", "still_using")}
            for x in p.get("current_products", [])[-5:]
        ],
        "avoid_ingredients": p.get("preferences", {}).get("avoid_ingredients", []),
    }


def update_user_profile(
    skin_type: str | None = None,
    add_allergies: list[str] | None = None,
    add_sensitivities: list[str] | None = None,
    add_goals: list[str] | None = None,
    add_avoid_ingredients: list[str] | None = None,
    product_name: str | None = None,
    product_feedback: str | None = None,
    still_using_product: bool | None = None,
) -> dict:
    """Save facts the user has stated about themselves to their profile.

    Only save what the user said plainly in this conversation (e.g. "I'm allergic
    to fragrance", "my skin is oily", "the CeraVe cream broke me out"). Never save
    guesses from a photo. Pass only the fields to change.

    Args:
        skin_type: One of dry, oily, combination, normal, sensitive.
        add_allergies: Ingredients the user is allergic to.
        add_sensitivities: Ingredients or kinds of product that irritate them.
        add_goals: Goals such as "fade dark spots" or "fewer closed comedones".
        add_avoid_ingredients: Ingredients they want to avoid for other reasons (e.g. vegan, pregnancy).
        product_name: A product they use or used, for feedback.
        product_feedback: How that product worked for them.
        still_using_product: Whether they still use it.

    Returns:
        saved: list of what changed, or logged_in=False if the user is anonymous.
    """
    ctx = current()
    if not ctx.email:
        return {
            "logged_in": False,
            "saved": [],
            "note": "Anonymous user: nothing saved. Suggest logging in to keep a profile.",
        }
    pm = profiles()
    p = pm.load_profile(ctx.email)
    saved = []

    if skin_type and skin_type.lower() in _SKIN_TYPES:
        p["skin_type"] = skin_type.lower()
        saved.append(f"skin_type={p['skin_type']}")

    def add(field: str, items: list[str] | None, container: dict) -> None:
        for item in items or []:
            item = item.strip().lower()
            if item and item not in container.setdefault(field, []):
                container[field].append(item)
                saved.append(f"{field}+={item}")

    add("allergies", add_allergies, p)
    add("sensitivities", add_sensitivities, p)
    add("goals", add_goals, p)
    add("avoid_ingredients", add_avoid_ingredients, p.setdefault("preferences", {}))

    if saved:
        pm.save_profile(ctx.email, p)
    if product_name and product_feedback:
        pm.add_product_feedback(
            ctx.email, product_name, product_feedback, True if still_using_product is None else still_using_product
        )
        saved.append(f"product_feedback:{product_name}")
    return {"logged_in": True, "saved": saved}


def get_context() -> dict:
    """Read the user's current situation: local weather, upcoming calendar events, recent chats.

    Use it for daily routine or sunscreen advice and whenever weather or plans
    could change the answer (UV, humidity, an outdoor event, a trip).

    Returns:
        weather: formatted weather text, or empty if the app sent none.
        calendar: upcoming events in the next 7 days with outdoor flags.
        recent_chats: short summary of what the user raised in the last 7 days.
    """
    ctx = current()
    out = {"weather": format_weather_context(ctx.weather), "calendar": "", "recent_chats": ""}
    try:
        out["calendar"] = calendar().get_calendar_context_summary(ctx.identifier)
    except Exception as e:  # a bad calendar entry must not break the chat
        out["calendar_error"] = str(e)
    if ctx.email:
        out["recent_chats"] = chat_log().get_conversation_summary(ctx.email)
    return out
