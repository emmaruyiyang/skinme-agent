"""The agent's 9 tools. Each is a plain function: the docstring and type hints are its declaration.

TOOLS holds them wrapped by `traced`, which logs each call for the UI without changing the declaration.
"""

from skinme.tools.knowledge import search_derm_knowledge
from skinme.tools.photos import analyze_skin_photo, compare_skin_photos
from skinme.tools.products import find_dupes, search_products
from skinme.tools.trace import traced
from skinme.tools.user import get_context, get_user_profile, update_user_profile
from skinme.tools.web import search_web

_FUNCTIONS = [
    search_derm_knowledge,
    search_products,
    get_user_profile,
    update_user_profile,
    get_context,
    compare_skin_photos,
    analyze_skin_photo,
    find_dupes,
    search_web,
]
TOOLS = [traced(f) for f in _FUNCTIONS]

__all__ = [f.__name__ for f in _FUNCTIONS] + ["TOOLS"]
