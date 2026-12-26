from skinme.context import current
from skinme.stores import ingredients as ing
from skinme.stores.products import get_product_store
from skinme.users import profiles


def _profile_avoid() -> list[str]:
    """Allergies, sensitivities and avoid-list from the user's profile. Applied whatever the model asks."""
    ctx = current()
    if not ctx.email:
        return []
    p = profiles().load_profile(ctx.email)
    return [
        *p.get("allergies", []),
        *p.get("sensitivities", []),
        *p.get("preferences", {}).get("avoid_ingredients", []),
    ]


def search_products(
    must_have: list[str],
    nice_to_have: list[str] | None = None,
    avoid: list[str] | None = None,
    category: str | None = None,
) -> dict:
    """Find skincare products in the catalog by ingredient.

    Products containing any `must_have` ingredient are fetched, products containing
    an avoided ingredient are dropped, and the rest are ranked: +10 for each
    must-have present, +5 for each nice-to-have. The user's allergies and
    avoid-list from their profile are always excluded too; you do not need to
    repeat them.

    Args:
        must_have: Key active ingredients, in English INCI or common names, e.g. ["salicylic acid"].
        nice_to_have: Supporting ingredients that raise the rank, e.g. ["niacinamide", "zinc"].
        avoid: Ingredients to exclude for this request, e.g. ["fragrance", "alcohol"].
        category: Optional product type to restrict to, e.g. "moisturizer", "serum", "cleanser", "sunscreen", "eye".

    Returns:
        products: up to 5 products with title, brand, category, ingredients (truncated), buy_links, score.
        excluded_for_profile: the profile ingredients that were excluded.
    """
    nice_to_have = nice_to_have or []
    avoid_all = [*(avoid or []), *_profile_avoid()]
    store = get_product_store()
    cands = store.candidates(must_have + nice_to_have, category=category or None)
    if not cands and category:
        cands = store.candidates(must_have + nice_to_have)
    ranked = ing.rank(cands, must_have, nice_to_have, avoid_all, limit=5)
    return {"products": ranked, "excluded_for_profile": _profile_avoid(), "candidates_checked": len(cands)}


def find_dupes(product: str, max_price_usd: float = 0.0) -> dict:
    """Find cheaper or alternative products with a similar formula ("dupes").

    Looks the product up in the catalog by name, takes its formula signature
    (key actives plus the first non-filler ingredients, which are the most
    concentrated) and compares it with other products of the same type. A dupe
    shares the key actives; it is not identical, and the differences are listed.
    If the product is not in the catalog, pass its ingredient list instead.

    Args:
        product: Product name with brand, e.g. "CeraVe PM Facial Moisturizing Lotion",
            or a full comma-separated ingredient list.
        max_price_usd: Optional price ceiling in USD (0 = no limit), applied only where a price is known.

    Returns:
        original: the matched product (or "custom ingredient list").
        dupes: up to 5 products with similarity (0-1), shared ingredients, what each lacks or adds,
            and price when known.
    """
    store = get_product_store()
    original = None
    if product.count(",") >= 4:
        inci = ing.parse_inci(product)
        label, category = "custom ingredient list", None
    else:
        matches = store.find_by_name(product, limit=3)
        if not matches:
            return {
                "original": None,
                "dupes": [],
                "error": f"'{product}' not found in the catalog; ask the user for its ingredient list",
            }
        original = matches[0]
        inci = ing.parse_inci(original.ingredients)
        label, category = original.title, original.category

    sig = ing.signature(inci)
    if not sig:
        return {"original": label, "dupes": [], "error": "could not read an ingredient list"}
    avoid = _profile_avoid()
    cands = store.candidates(sig[:4], category=category or None, limit=600)

    scored = []
    for c in cands:
        if original and c.id == original.id:
            continue
        if original and c.title.lower() == original.title.lower():
            continue
        if ing.excluded_by(c, avoid):
            continue
        if max_price_usd and c.price is not None and c.price > max_price_usd:
            continue
        sim = ing.similarity(inci, ing.parse_inci(c.ingredients))
        if sim["score"] >= 0.35:
            scored.append((sim["score"], c, sim))
    scored.sort(key=lambda t: (-t[0], t[1].price if t[1].price is not None else 1e9))

    dupes = []
    for s, c, sim in scored[:5]:
        d = c.brief(max_ingredients=250)
        d.update(
            similarity=s,
            shared=sim["shared"],
            missing_vs_original=sim["only_in_original"],
            extra_vs_original=sim["only_in_candidate"],
        )
        dupes.append(d)
    out = {"original": original.brief(250) if original else label, "signature": sig, "dupes": dupes}
    if not any(d.get("price_usd") for d in dupes):
        out["note"] = "No price snapshot for these products; compare prices on the buy links."
    return out
