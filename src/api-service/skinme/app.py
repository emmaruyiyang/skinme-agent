"""SkinMe v2 API. Keeps every v1 endpoint and response shape; /chat now runs the tool agent."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from skinme.agent import agent
from skinme.config import get_settings
from skinme.context import RequestContext, reset_context, set_context
from skinme.users import auth, calendar, chat_log, photos, user_key
from skinme.users.weather import generate_weather_advice

app = FastAPI(title="SkinMe API", version="2.0.0", root_path=os.environ.get("ROOT_PATH", ""))
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_IMAGE_BYTES = 10 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


# ---------- models ----------


class ToolCall(BaseModel):
    name: str
    args: Dict[str, Any] = {}
    ok: bool = True
    summary: List[str] = []
    ms: int = 0


class ChatResponse(BaseModel):
    response: str
    session_id: str
    tools_used: List[str] = []
    tool_calls: List[ToolCall] = []


class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    success: bool
    user: Optional[Dict] = None
    token: Optional[str] = None
    error: Optional[str] = None


class ImageAnalysisRequest(BaseModel):
    user: str
    max_images: Optional[int] = None


class CalendarSaveRequest(BaseModel):
    email: Optional[str] = None
    session_id: Optional[str] = None
    events: List[Dict]


class WeatherSkincareRequest(BaseModel):
    temperature: float
    humidity: int
    uv_index: int
    weather_condition: str
    location: Optional[str] = None
    language: Optional[str] = "en"


class WeatherSkincareResponse(BaseModel):
    advice: str
    temperature: float
    humidity: int
    uv_index: int


def _read_image(image: Optional[UploadFile]) -> tuple[bytes | None, str]:
    if image is None:
        return None, "image/jpeg"
    data = image.file.read()
    if not data:
        return None, "image/jpeg"
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Image larger than 10 MB")
    mime = image.content_type if image.content_type in IMAGE_TYPES else "image/jpeg"
    return data, mime


# ---------- health ----------


@app.get("/")
def index():
    return {"message": "SkinMe API v2", "env": get_settings().env}


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- auth ----------


@app.post("/auth/register", response_model=AuthResponse)
def register(req: RegisterRequest):
    return AuthResponse(**auth().register_user(email=req.email, password=req.password, name=req.name))


@app.post("/auth/login", response_model=AuthResponse)
def login(req: LoginRequest):
    return AuthResponse(**auth().login_user(email=req.email, password=req.password))


@app.get("/auth/check-email/{email}")
def check_email(email: str):
    exists = auth().email_exists(email)
    return {"exists": exists, "message": "Email is already registered" if exists else "Email is available"}


# ---------- chat ----------


@app.post("/chat", response_model=ChatResponse)
def chat(
    message: str = Form(...),
    session_id: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    weather: Optional[str] = Form(None),
):
    img, mime = _read_image(image)
    weather_data = None
    if weather:
        try:
            weather_data = json.loads(weather)
        except json.JSONDecodeError:
            weather_data = None
    if img and email:
        photos().upload_bytes(email, img, mime)
    result = agent.run(message, session_id=session_id, email=email, image=img, image_mime=mime, weather=weather_data)
    if email:
        try:
            chat_log().log_conversation_turn(email, message, result["response"], image_uploaded=img is not None)
        except Exception as e:  # logging must not break the reply
            print(f"chat log failed: {e}")
    return ChatResponse(**result)


@app.post("/analyze-photo")
def analyze_photo(
    image: UploadFile = File(...),
    email: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    focus: Optional[str] = Form(None),
    language: str = Form("English"),
):
    """Photo-first report for the dark circles / closed comedones / oiliness tabs. No chat needed."""
    from skinme.tools.photos import analyze_photo_bytes

    img, mime = _read_image(image)
    if img is None:
        raise HTTPException(400, "Empty image")
    report = analyze_photo_bytes(img, mime, focus=focus, language=language)
    saved = photos().upload_bytes(email, img, mime) if email else None
    return {"report": report, "saved": bool(saved), "session_id": session_id or str(uuid.uuid4())}


@app.post("/analyze-images")
def analyze_images(req: ImageAnalysisRequest):
    """Photo-history comparison (v1 endpoint), now the compare_skin_photos tool."""
    from skinme.tools.photos import compare_skin_photos

    token = set_context(RequestContext(session_id=req.user, email=req.user if "@" in req.user else None))
    try:
        r = compare_skin_photos(req.max_images or 6)
    finally:
        reset_context(token)
    return {
        "message": r.get("summary") or r.get("error", ""),
        "image_count": r.get("photo_count", 0),
        "days": r.get("dates", []),
    }


@app.get("/session/{session_id}/history")
def session_history(session_id: str):
    return {"session_id": session_id, "history": agent.history(session_id)}


@app.delete("/session/{session_id}")
def clear_session(session_id: str):
    agent.clear(session_id)
    return {"status": "cleared", "session_id": session_id}


@app.get("/chat-history/{email}")
def chat_history(email: str, days: int = 7, limit: int = 100):
    return {"conversations": chat_log().get_recent_conversations(email=email, days=days, limit=limit)}


# ---------- calendar ----------


@app.post("/calendar/save")
def calendar_save(req: CalendarSaveRequest):
    identifier = req.email or req.session_id
    if not identifier:
        return {"success": False, "message": "Either email or session_id must be provided"}
    ok = calendar().save_events(identifier=identifier, events=req.events)
    return {"success": ok, "message": "Events saved successfully" if ok else "Failed to save events"}


@app.get("/calendar/load/{identifier}")
def calendar_load(identifier: str):
    return {"events": calendar().load_events(identifier=identifier)}


# ---------- skin photos ----------


def _photo_prefix(identifier: str) -> str:
    return f"{photos().image_prefix}/{user_key(identifier)}/"


def _load_notes(identifier: str) -> dict:
    blob = photos().bucket.blob(_photo_prefix(identifier) + "notes.json")
    try:
        return json.loads(blob.download_as_text()) if blob.exists() else {}
    except Exception:
        return {}


@app.get("/skin-photos/{identifier}")
def skin_photos(identifier: str, request: Request):
    from skinme.tools.photos import _taken_at

    notes = _load_notes(identifier)
    base = str(request.base_url).rstrip("/")
    blobs = [
        b
        for b in photos().bucket.list_blobs(prefix=_photo_prefix(identifier))
        if not b.name.endswith(("/", "notes.json"))
    ]
    out = []
    for b in blobs:
        filename = b.name.split("/")[-1]
        taken = _taken_at(filename)
        date = taken.strftime("%Y-%m-%d") if taken else b.time_created.strftime("%Y-%m-%d")
        out.append(
            {
                "date": date,
                "imageUrl": f"{base}/skin-photos/{identifier}/image/{filename}",
                "note": notes.get(date, ""),
                "_t": taken or b.time_created.replace(tzinfo=None),
            }
        )
    out.sort(key=lambda p: p.pop("_t"))
    return {"photos": out}


@app.get("/skin-photos/{identifier}/image/{filename}")
def skin_photo_image(identifier: str, filename: str):
    if "/" in filename or ".." in filename:
        return Response("Invalid filename", status_code=400)
    blob = photos().bucket.blob(_photo_prefix(identifier) + filename)
    if not blob.exists():
        return Response("Image not found", status_code=404)
    from skinme.tools.photos import _mime

    return Response(content=blob.download_as_bytes(), media_type=_mime(filename))


@app.post("/skin-photos/{identifier}/note")
def skin_photo_note(identifier: str, date: str = Form(...), note: str = Form(...)):
    notes = _load_notes(identifier)
    notes[date] = note
    try:
        photos().bucket.blob(_photo_prefix(identifier) + "notes.json").upload_from_string(
            json.dumps(notes), content_type="application/json"
        )
        return {"success": True, "message": "Note saved"}
    except Exception as e:
        return {"success": False, "message": str(e)}


# ---------- weather ----------


@app.get("/weather/fetch")
async def weather_fetch(lat: Optional[float] = None, lon: Optional[float] = None):
    url = (
        f"https://wttr.in/{lat},{lon}?format=j1"
        if lat is not None and lon is not None
        else "https://wttr.in/?format=j1"
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        return r.json()


@app.post("/weather/skincare-advice", response_model=WeatherSkincareResponse)
def weather_advice(req: WeatherSkincareRequest):
    advice = generate_weather_advice(req.temperature, req.humidity, req.uv_index, req.weather_condition, req.language)
    return WeatherSkincareResponse(
        advice=advice, temperature=req.temperature, humidity=req.humidity, uv_index=req.uv_index
    )


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))


if __name__ == "__main__":
    main()
