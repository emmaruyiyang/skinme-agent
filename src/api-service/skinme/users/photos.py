"""
Image Upload Handler - Save user-uploaded images to GCS with proper naming
"""

import os
import base64
from datetime import datetime, timezone
from typing import Optional
from skinme.stores.blob import get_bucket
from .profiles import sanitize_email

GCS_IMAGE_PREFIX = os.getenv("GCS_IMAGE_PREFIX", "user_image")


class ImageUploadHandler:
    """Handle uploading user images to GCS with proper naming convention."""

    def __init__(self, bucket=None):
        self.bucket = bucket or get_bucket()
        self.image_prefix = GCS_IMAGE_PREFIX

    def upload_image(self, email: str, image_data: str, image_format: str = "jpg") -> Optional[str]:
        """
        Upload user image to GCS.

        Args:
            email: User's email address
            image_data: Base64 encoded image data
            image_format: Image format (jpg, png, etc.)

        Returns:
            GCS path to uploaded image, or None if failed
        """
        username = sanitize_email(email)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        # Generate filename: username_YYYYMMDD_HHMMSS.ext
        timestamp = now.strftime("%Y%m%d_%H%M%S")
        filename = f"{username}_{timestamp}.{image_format.lower()}"

        # Full GCS path
        blob_path = f"{self.image_prefix}/{username}/{filename}"
        blob = self.bucket.blob(blob_path)

        try:
            # Decode base64 image data
            image_bytes = base64.b64decode(image_data)

            # Set content type
            content_type_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif"}
            content_type = content_type_map.get(image_format.lower(), "image/jpeg")

            # Upload to GCS
            blob.upload_from_string(image_bytes, content_type=content_type)

            print(f"Image uploaded: {blob_path}")
            return blob_path

        except Exception as e:
            print(f"Error uploading image for {username}: {e}")
            return None

    def upload_bytes(self, identifier: str, image_bytes: bytes, mime: str = "image/jpeg") -> Optional[str]:
        """Save raw image bytes as user_image/{user}/{user}_YYYYMMDD_HHMMSS.ext. Returns the blob path."""
        username = sanitize_email(identifier) if "@" in identifier else identifier
        ext = {"image/png": "png", "image/webp": "webp"}.get(mime, "jpg")
        timestamp = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y%m%d_%H%M%S")
        blob_path = f"{self.image_prefix}/{username}/{username}_{timestamp}.{ext}"
        try:
            self.bucket.blob(blob_path).upload_from_string(image_bytes, content_type=mime)
            return blob_path
        except Exception as e:
            print(f"Error uploading image for {username}: {e}")
            return None

    def get_user_image_count(self, email: str) -> int:
        """Get total number of images uploaded by user."""
        username = sanitize_email(email)
        prefix = f"{self.image_prefix}/{username}/"

        blobs = list(self.bucket.list_blobs(prefix=prefix))
        return len([b for b in blobs if not b.name.endswith("/")])

    def get_recent_images(self, email: str, limit: int = 5) -> list:
        """
        Get list of recent images uploaded by user.

        Args:
            email: User's email
            limit: Maximum number of images to return

        Returns:
            List of image blob paths
        """
        username = sanitize_email(email)
        prefix = f"{self.image_prefix}/{username}/"

        blobs = [blob for blob in self.bucket.list_blobs(prefix=prefix) if not blob.name.endswith("/")]

        # Sort by time_created (most recent first)
        blobs.sort(key=lambda b: b.time_created, reverse=True)

        return [blob.name for blob in blobs[:limit]]
