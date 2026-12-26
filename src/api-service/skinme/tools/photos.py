import re
from datetime import datetime

from google.genai import types

from skinme.config import get_settings
from skinme.context import current
from skinme.llm import generate_json, get_client
from skinme.users import photos, user_key

_SEVERITY = {"type": "INTEGER", "description": "0 none, 1 mild, 2 moderate, 3 marked"}
_AREAS = {"type": "ARRAY", "items": {"type": "STRING"}}

REPORT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "image_quality": {
            "type": "OBJECT",
            "properties": {"usable": {"type": "BOOLEAN"}, "issues": {"type": "ARRAY", "items": {"type": "STRING"}}},
            "required": ["usable", "issues"],
        },
        "dark_circles": {
            "type": "OBJECT",
            "properties": {
                "severity": _SEVERITY,
                "likely_type": {
                    "type": "STRING",
                    "enum": ["none", "pigmented", "vascular", "structural", "mixed", "unclear"],
                },
                "observations": {"type": "STRING"},
            },
            "required": ["severity", "likely_type", "observations"],
        },
        "closed_comedones": {
            "type": "OBJECT",
            "properties": {"severity": _SEVERITY, "areas": _AREAS, "observations": {"type": "STRING"}},
            "required": ["severity", "areas", "observations"],
        },
        "oiliness": {
            "type": "OBJECT",
            "properties": {"severity": _SEVERITY, "areas": _AREAS, "observations": {"type": "STRING"}},
            "required": ["severity", "areas", "observations"],
        },
        "other_observations": {"type": "ARRAY", "items": {"type": "STRING"}},
        "see_a_doctor": {"type": "BOOLEAN"},
        "see_a_doctor_reason": {"type": "STRING"},
    },
    "required": ["image_quality", "dark_circles", "closed_comedones", "oiliness", "other_observations", "see_a_doctor"],
}

REPORT_PROMPT = """You are a cosmetic skin analyst looking at one face photo. This is not a medical diagnosis.
Rate only what is visible, on 0-3 (0 none, 1 mild, 2 moderate, 3 marked), for three concerns:
- dark_circles: under-eye darkness. likely_type: pigmented (brown), vascular (blue/purple),
  structural (hollows/shadow), mixed, or unclear.
- closed_comedones: small skin-coloured bumps without an open pore; list areas (forehead, cheeks, chin, jawline, nose).
- oiliness: visible shine or sebum; list areas (T-zone, cheeks...).
Lighting, filters, make-up and blur change what you can see: when they do, say so in image_quality.issues
and lower your confidence in observations rather than guessing. If the photo is not a face or is unusable,
set usable=false and all severities to 0.
Set see_a_doctor=true only for signs that need a dermatologist (inflamed cystic acne, a changing mole,
spreading rash, signs of infection), with the reason.
{focus}Write observations in {lang}, one or two short sentences each."""


def analyze_photo_bytes(
    image: bytes, mime: str = "image/jpeg", focus: str | None = None, language: str = "English"
) -> dict:
    """Structured report for the photo tabs (dark circles, closed comedones, oiliness)."""
    focus_line = f"The user is most interested in: {focus}.\n" if focus else ""
    prompt = [types.Part.from_bytes(data=image, mime_type=mime), REPORT_PROMPT.format(focus=focus_line, lang=language)]
    return generate_json(prompt, REPORT_SCHEMA)


def analyze_skin_photo(focus: str | None = None) -> dict:
    """Score the photo the user sent in this message for dark circles, closed comedones and oiliness.

    Use it whenever the user sends a face photo and asks what you see, how bad
    something is, or what to do about it. If no photo came with this message,
    the user's most recent saved photo is used. Scores are 0-3 and describe what
    is visible, not a diagnosis.

    Args:
        focus: Optional concern the user asked about, e.g. "dark circles" or "closed comedones".

    Returns:
        report: image_quality, dark_circles, closed_comedones, oiliness (each with severity 0-3 and
        observations), other_observations, see_a_doctor; or an error if there is no photo.
    """
    ctx = current()
    image, mime, source = ctx.image, ctx.image_mime, "this message"
    if image is None:
        latest = _user_photo_blobs(ctx.identifier)[-1:]
        if not latest:
            return {
                "error": "No photo in this message and none saved. Ask the user to send a clear, front-lit face photo."
            }
        image, mime, source = latest[0].download_as_bytes(), _mime(latest[0].name), "most recent saved photo"
    report = analyze_photo_bytes(image, mime, focus)
    return {"source": source, "report": report}


# ---------- photo history ----------

_DATED = re.compile(r"_(\d{8})_(\d{6})\.(jpe?g|png|webp)$", re.I)


def _mime(name: str) -> str:
    n = name.lower()
    return "image/png" if n.endswith(".png") else "image/webp" if n.endswith(".webp") else "image/jpeg"


def _taken_at(name: str) -> datetime | None:
    m = _DATED.search(name)
    return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S") if m else None


def _user_photo_blobs(identifier: str) -> list:
    prefix = f"{photos().image_prefix}/{user_key(identifier)}/"
    blobs = [b for b in photos().bucket.list_blobs(prefix=prefix) if _taken_at(b.name)]
    return sorted(blobs, key=lambda b: _taken_at(b.name))


def compare_skin_photos(max_photos: int = 6) -> dict:
    """Compare the user's saved skin photos over time and say what improved or got worse.

    Use it when the user asks about progress ("is my skin getting better?",
    "has the retinol helped?"). Uses up to `max_photos` photos spread across the
    whole history (always including the first and the latest).

    Args:
        max_photos: How many photos to compare, 2-8.

    Returns:
        summary: per-date observations and the overall trend; dates: the dates compared;
        photo_count: photos on file.
    """
    ctx = current()
    blobs = _user_photo_blobs(ctx.identifier)
    if len(blobs) < 2:
        return {"photo_count": len(blobs), "summary": "", "error": "Need at least two saved photos to compare."}
    n = max(2, min(int(max_photos or 6), 8))
    if len(blobs) > n:  # spread picks evenly, keep first and last
        idx = sorted({round(i * (len(blobs) - 1) / (n - 1)) for i in range(n)})
        blobs = [blobs[i] for i in idx]

    parts: list = [
        "You are a cosmetic skin analyst comparing one person's photos over time. Not a diagnosis. "
        "For each date, note dark circles, closed comedones, oiliness, acne/redness and texture. "
        "Then say what improved, worsened or stayed the same, and how sure you can be given lighting "
        "and angle differences. Only describe what is visible. Be concise."
    ]
    dates = []
    for b in blobs:
        d = _taken_at(b.name).strftime("%Y-%m-%d")
        dates.append(d)
        parts += [f"Photo taken {d}:", types.Part.from_bytes(data=b.download_as_bytes(), mime_type=_mime(b.name))]
    resp = get_client().models.generate_content(model=get_settings().vision_model, contents=parts)
    return {"photo_count": len(_user_photo_blobs(ctx.identifier)), "dates": dates, "summary": resp.text}
