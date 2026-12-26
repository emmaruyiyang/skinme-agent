"""User data: accounts, profiles, chat logs, calendar, photos. All stored through stores.blob.get_bucket()."""

from functools import lru_cache

from skinme.users.auth import AuthManager
from skinme.users.calendar import CalendarManager
from skinme.users.chat_log import ChatLogger
from skinme.users.photos import ImageUploadHandler
from skinme.users.profiles import UserProfileManager, sanitize_email


@lru_cache(maxsize=1)
def auth() -> AuthManager:
    return AuthManager()


@lru_cache(maxsize=1)
def profiles() -> UserProfileManager:
    return UserProfileManager()


@lru_cache(maxsize=1)
def chat_log() -> ChatLogger:
    return ChatLogger()


@lru_cache(maxsize=1)
def calendar() -> CalendarManager:
    return CalendarManager()


@lru_cache(maxsize=1)
def photos() -> ImageUploadHandler:
    return ImageUploadHandler()


def user_key(identifier: str) -> str:
    """Folder name for a user: sanitized email, or the anonymous session id as given."""
    return sanitize_email(identifier) if "@" in identifier else identifier


__all__ = ["auth", "profiles", "chat_log", "calendar", "photos", "sanitize_email", "user_key"]
