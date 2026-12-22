"""
FastAPI Application for Skincare RAG Pipeline
"""

import json
import os
import uvicorn
from typing import Optional, List, Dict
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from runner import runner
from fastapi import FastAPI, Form, File, UploadFile, Request, Response
import base64
import sys
from agent.auth import auth_manager
from agent.personalization.weather_utils import generate_weather_advice

# Add agent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

# Get ROOT_PATH from environment for proxy/ingress path prefix support
ROOT_PATH = os.environ.get("ROOT_PATH", "")

app = FastAPI(title="Skincare RAG API", version="1.0.0", root_path=ROOT_PATH)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust as needed for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response Models
class ChatResponse(BaseModel):
    response: str
    session_id: str


class HealthResponse(BaseModel):
    status: str


class SessionHistoryResponse(BaseModel):
    session_id: str
    history: List[Dict]


class ImageAnalysisRequest(BaseModel):
    user: str
    max_images: Optional[int] = None


class WeatherSkincareRequest(BaseModel):
    temperature: float  # Celsius
    humidity: int  # 0-100
    uv_index: int  # 0-11+
    weather_condition: str
    location: Optional[str] = None
    language: Optional[str] = "en"  # "en" or "zh"


class WeatherSkincareResponse(BaseModel):
    advice: str
    temperature: float
    humidity: int
    uv_index: int


# Authentication Models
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


# API Endpoints


# Routes
@app.get("/")
async def get_index():
    return {"message": "Welcome to AC215-Skincare RAG API Service"}


@app.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint"""
    return HealthResponse(status="ok")


# Authentication Endpoints
@app.post("/auth/register", response_model=AuthResponse)
async def register(request: RegisterRequest):
    """
    Register a new user.

    Validates:
    - Email is not already registered
    - Password meets minimum requirements

    Returns user data and authentication token on success.
    """
    result = auth_manager.register_user(email=request.email, password=request.password, name=request.name)
    return AuthResponse(**result)


@app.post("/auth/login", response_model=AuthResponse)
async def login(request: LoginRequest):
    """
    Authenticate user login.

    Validates email and password against stored credentials in GCS.
    Returns user data and authentication token on success.
    """
    result = auth_manager.login_user(email=request.email, password=request.password)
    return AuthResponse(**result)


@app.get("/auth/check-email/{email}")
async def check_email(email: str):
    """
    Check if email is already registered.

    Useful for frontend validation during registration.
    """
    exists = auth_manager.email_exists(email)
    return {"exists": exists, "message": "Email is already registered" if exists else "Email is available"}


@app.post("/chat", response_model=ChatResponse)
async def chat(
    message: str = Form(...),
    session_id: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    weather: Optional[str] = Form(None),  # JSON string of weather data
):
    """Non-streaming endpoint - returns complete response with conversation history"""
    # Convert uploaded image to base64 if provided
    user_image = None
    if image:
        image_bytes = await image.read()
        user_image = base64.b64encode(image_bytes).decode("utf-8")

    # Parse weather data if provided
    weather_data = None
    if weather:
        weather_data = json.loads(weather)

    result = await runner.run(message, session_id, user_image, email, weather_data)
    return ChatResponse(response=result["response"], session_id=result["session_id"])


@app.post("/analyze-images")
async def analyze_images(request: ImageAnalysisRequest):
    """
    Trigger image history analysis for a user. Downloads images from GCS once and summarizes day-over-day changes.
    """
    result = await runner.analyze_images(user=request.user, max_images=request.max_images)
    return result


# Calendar Endpoints
class CalendarSaveRequest(BaseModel):
    email: Optional[str] = None
    session_id: Optional[str] = None
    events: List[Dict]


@app.post("/calendar/save")
async def save_calendar_events(request: CalendarSaveRequest):
    """
    Save calendar events to GCS backend storage.
    Supports both logged-in users (email) and anonymous users (session_id).
    """
    from agent.personalization.calendar_manager import calendar_manager

    # Use email if provided, otherwise session_id
    identifier = request.email if request.email else request.session_id

    if not identifier:
        return {"success": False, "message": "Either email or session_id must be provided"}

    success = calendar_manager.save_events(identifier=identifier, events=request.events)
    return {"success": success, "message": "Events saved successfully" if success else "Failed to save events"}


@app.get("/calendar/load/{identifier}")
async def load_calendar_events(identifier: str):
    """
    Load calendar events from GCS backend storage.
    Identifier can be either email or session_id.
    """
    from agent.personalization.calendar_manager import calendar_manager

    events = calendar_manager.load_events(identifier=identifier)
    return {"events": events}


# Skin Progress Photos Endpoints
@app.get("/skin-photos/{identifier}")
async def get_skin_photos(identifier: str, request: Request):
    """
    Get all skin progress photos for a user.
    Identifier can be either email or session_id.
    Returns photos sorted by date (oldest first).
    """
    from agent.personalization.image_upload_handler import image_upload_handler
    from agent.personalization.user_profile_manager import sanitize_email

    photos = []
    identifier_clean = sanitize_email(identifier) if "@" in identifier else identifier

    prefix = f"user_image/{identifier_clean}/"

    # Load notes from GCS
    notes_data = {}
    try:
        notes_blob = image_upload_handler.bucket.blob(f"{prefix}notes.json")
        if notes_blob.exists():
            import json

            notes_data = json.loads(notes_blob.download_as_text())
    except Exception as e:
        print(f"Error loading notes for {identifier}: {e}")

    try:
        blobs = [
            blob
            for blob in image_upload_handler.bucket.list_blobs(prefix=prefix)
            if not blob.name.endswith("/") and not blob.name.endswith("notes.json")
        ]
        blobs.sort(key=lambda b: b.time_created)

        # Get the base URL for the API
        base_url = str(request.base_url).rstrip("/")

        for blob in blobs:
            filename = blob.name.split("/")[-1]

            # Use proxy endpoint instead of signed URL
            # This works without private key
            proxy_url = f"{base_url}/skin-photos/{identifier}/image/{filename}"

            # Extract date from filename: username_YYYYMMDD_HHMMSS.ext
            # Need to find the date part (8 digits)
            parts = filename.replace(".jpg", "").replace(".png", "").split("_")
            date_str = None
            for part in parts:
                if len(part) == 8 and part.isdigit():
                    date_str = part
                    break

            if date_str:
                formatted_date = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"
            else:
                formatted_date = blob.time_created.strftime("%Y-%m-%d")

            photos.append({"date": formatted_date, "imageUrl": proxy_url, "note": notes_data.get(formatted_date, "")})
    except Exception as e:
        print(f"Error fetching photos for {identifier}: {e}")

    return {"photos": photos}


@app.get("/skin-photos/{identifier}/image/{filename}")
async def get_photo_image(identifier: str, filename: str):
    """Proxy endpoint to serve images directly without signed URLs"""
    from agent.personalization.image_upload_handler import image_upload_handler
    from agent.personalization.user_profile_manager import sanitize_email

    identifier_clean = sanitize_email(identifier) if "@" in identifier else identifier
    blob_path = f"user_image/{identifier_clean}/{filename}"

    try:
        blob = image_upload_handler.bucket.blob(blob_path)
        if not blob.exists():
            return Response(content="Image not found", status_code=404)

        # Download image data
        image_data = blob.download_as_bytes()

        # Set content type based on file extension
        if filename.lower().endswith(".png"):
            media_type = "image/png"
        elif filename.lower().endswith(".webp"):
            media_type = "image/webp"
        else:
            media_type = "image/jpeg"

        return Response(content=image_data, media_type=media_type)
    except Exception as e:
        print(f"Error serving image {blob_path}: {e}")
        return Response(content="Error loading image", status_code=500)


@app.post("/skin-photos/{identifier}/note")
async def update_photo_note(identifier: str, date: str = Form(...), note: str = Form(...)):
    """
    Update a note for a specific photo.
    Stores notes in GCS as JSON: user_image/{identifier}/notes.json
    """
    from agent.personalization.image_upload_handler import image_upload_handler
    from agent.personalization.user_profile_manager import sanitize_email
    import json

    identifier_clean = sanitize_email(identifier) if "@" in identifier else identifier
    notes_path = f"user_image/{identifier_clean}/notes.json"

    try:
        # Load existing notes
        blob = image_upload_handler.bucket.blob(notes_path)
        if blob.exists():
            notes_data = json.loads(blob.download_as_text())
        else:
            notes_data = {}

        # Update note for this date
        notes_data[date] = note

        # Save back to GCS
        blob.upload_from_string(json.dumps(notes_data), content_type="application/json")

        return {"success": True, "message": "Note saved"}
    except Exception as e:
        print(f"Error saving note for {identifier}: {e}")
        return {"success": False, "message": str(e)}


# Chat History Endpoints
@app.get("/chat-history/{email}")
async def get_chat_history(email: str, days: int = 7, limit: int = 100):
    """
    Get recent chat history for a logged-in user.
    Returns conversation logs from the past N days.
    """
    from agent.personalization.chat_logger import chat_logger

    conversations = chat_logger.get_recent_conversations(email=email, days=days, limit=limit)
    return {"conversations": conversations}


@app.get("/session/{session_id}/history", response_model=SessionHistoryResponse)
async def get_session_history(session_id: str):
    """Retrieve conversation history for a session"""
    history = await runner.get_session_history(session_id)
    return SessionHistoryResponse(session_id=session_id, history=history)


@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    """Clear a specific session"""
    runner.clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}


@app.get("/weather/fetch")
async def fetch_weather(lat: Optional[float] = None, lon: Optional[float] = None):
    """Proxy endpoint to fetch weather data from wttr.in API to avoid CORS issues."""
    import httpx

    url = (
        f"https://wttr.in/{lat},{lon}?format=j1"
        if lat is not None and lon is not None
        else "https://wttr.in/?format=j1"
    )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()
    except httpx.TimeoutException:
        print(f"Timeout fetching weather from {url}")
        raise
    except Exception as e:
        print(f"Error fetching weather: {e}")
        raise


@app.post("/weather/skincare-advice", response_model=WeatherSkincareResponse)
async def weather_skincare_advice(request: WeatherSkincareRequest):
    """
    Generate skincare advice based on weather conditions.

    This endpoint provides personalized skincare recommendations considering:
    - Temperature and humidity levels
    - UV index
    - Current weather conditions
    - User's location (optional)
    - Preferred language (en/zh)
    """
    # Generate weather-based skincare advice
    advice_text = generate_weather_advice(
        temperature=request.temperature,
        humidity=request.humidity,
        uv_index=request.uv_index,
        weather_condition=request.weather_condition,
        language=request.language,
    )

    return WeatherSkincareResponse(
        advice=advice_text, temperature=request.temperature, humidity=request.humidity, uv_index=request.uv_index
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
