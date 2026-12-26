from google.genai import errors

from skinme.stores.knowledge import get_knowledge_store


def search_derm_knowledge(query: str) -> dict:
    """Search the dermatology knowledge base (textbook and review passages).

    Use it before explaining a skin condition, what an ingredient does, how strong
    it is, or what not to combine. Write the query in English, as a short question
    or topic, e.g. "closed comedones causes and treatment" or "niacinamide with vitamin C".

    Args:
        query: What to look up, in English.

    Returns:
        passages: up to 5 passages, each with text, source and a relevance score.
    """
    try:
        passages = get_knowledge_store().search(query, k=5)
    except FileNotFoundError as e:
        return {"passages": [], "error": str(e)}
    except errors.APIError as e:
        # e.g. the embedding quota is used up: answer without passages rather than fail the turn
        return {"passages": [], "error": f"knowledge base unavailable right now ({e.code})"}
    return {"passages": [p.as_dict() for p in passages]}
