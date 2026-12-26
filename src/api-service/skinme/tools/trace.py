"""Record every tool call of a request (arguments, time, a short result summary) for the UI.

`traced(fn)` keeps fn's name, docstring and signature, so the SDK declares the
same tool to Gemini; the record lands in the request's RequestContext.tool_log.
"""

import functools
import time

from skinme.context import current_or_none

MAX_TEXT = 160


def _short(value, limit: int = MAX_TEXT):
    if isinstance(value, str):
        return value if len(value) <= limit else value[: limit - 1] + "…"
    if isinstance(value, list):
        return [_short(v, 60) for v in value[:8]] + (["…"] if len(value) > 8 else [])
    return value


def _product(p: dict) -> str:
    return " · ".join(x for x in (p.get("brand"), p.get("title")) if x) or "?"


def summarize(name: str, result) -> list[str]:
    """A few readable lines about what a tool returned."""
    if not isinstance(result, dict):
        return [_short(str(result))]
    lines = [f"error: {_short(result['error'])}"] if result.get("error") else []

    if name == "search_derm_knowledge":
        ps = result.get("passages", [])
        lines.append(f"{len(ps)} passages")
        lines += [f"{p.get('source', '?')} ({p.get('score', 0):.2f})" for p in ps[:3]]
    elif name == "search_products":
        ps = result.get("products", [])
        lines.append(f"{len(ps)} products from {result.get('candidates_checked', 0)} candidates")
        lines += [_product(p) for p in ps[:5]]
        if result.get("excluded_for_profile"):
            lines.append("excluded: " + ", ".join(result["excluded_for_profile"][:8]))
    elif name == "find_dupes":
        orig = result.get("original")
        lines.append(f"original: {_product(orig) if isinstance(orig, dict) else orig}")
        lines += [
            f"{_product(d.get('product', d))} ({d.get('similarity', 0):.2f})" for d in result.get("dupes", [])[:5]
        ]
    elif name == "search_web":
        if result.get("answer"):
            lines.append(_short(result["answer"]))
        lines += [s.get("title") or s.get("url", "") for s in result.get("sources", [])[:4]]
    elif name == "get_user_profile":
        if not result.get("logged_in"):
            lines.append("anonymous: no saved profile")
        else:
            lines.append(f"skin type: {result.get('skin_type') or 'unknown'}")
            if result.get("allergies"):
                lines.append("allergies: " + ", ".join(result["allergies"]))
    elif name == "update_user_profile":
        saved = result.get("saved") or []
        lines.append("saved: " + ", ".join(saved) if saved else "nothing saved")
    elif name == "get_context":
        lines += [_short(result.get(k)) for k in ("weather", "calendar") if result.get(k)] or ["no weather or calendar"]
    elif name == "analyze_skin_photo":
        rep = result.get("report") or {}
        for k in ("dark_circles", "closed_comedones", "oiliness"):
            if isinstance(rep.get(k), dict):
                lines.append(f"{k}: {rep[k].get('severity')}/3")
    elif name == "compare_skin_photos":
        lines.append(f"{result.get('photo_count', 0)} photos")
        if result.get("dates"):
            lines.append(", ".join(result["dates"]))
    return lines[:7]


def traced(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        entry = {"name": fn.__name__, "args": {k: _short(v) for k, v in kwargs.items()}}
        t0 = time.perf_counter()
        try:
            result = fn(*args, **kwargs)
        except Exception as e:  # the SDK reports it to the model; the UI should see it too
            entry.update(ok=False, summary=[_short(f"{type(e).__name__}: {e}")])
            raise
        else:
            entry.update(
                ok=not (isinstance(result, dict) and result.get("error")), summary=summarize(fn.__name__, result)
            )
            return result
        finally:
            entry["ms"] = round((time.perf_counter() - t0) * 1000)
            ctx = current_or_none()
            if ctx is not None:
                ctx.tool_log.append(entry)

    return wrapper
