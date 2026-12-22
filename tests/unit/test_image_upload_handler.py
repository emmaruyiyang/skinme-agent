"""
Unit tests for image_upload_handler.py
Tests image upload functionality.
"""

import pytest
import base64
from unittest.mock import Mock, patch
from agent.personalization.image_upload_handler import ImageUploadHandler


class TestImageUploadHandler:
    """Test ImageUploadHandler class."""

    @pytest.fixture
    def mock_storage(self):
        """Mock GCS storage."""
        with patch('agent.personalization.image_upload_handler.storage.Client') as mock_client:
            mock_storage_client = Mock()
            mock_bucket = Mock()
            mock_storage_client.bucket.return_value = mock_bucket
            mock_client.return_value = mock_storage_client
            yield mock_client, mock_storage_client, mock_bucket

    @pytest.fixture
    def handler(self, mock_storage):
        """Create ImageUploadHandler instance."""
        return ImageUploadHandler()

    def test_upload_image_success(self, handler, mock_storage):
        """Should upload image successfully."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_bucket.blob.return_value = mock_blob

        # Create fake base64 image data
        fake_image = b"fake image data"
        image_data = base64.b64encode(fake_image).decode('utf-8')

        result = handler.upload_image("test@example.com", image_data, "jpg")

        assert result is not None
        assert "user_image/" in result
        mock_blob.upload_from_string.assert_called_once()

    def test_upload_image_with_png(self, handler, mock_storage):
        """Should handle PNG format."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_bucket.blob.return_value = mock_blob

        fake_image = b"fake png data"
        image_data = base64.b64encode(fake_image).decode('utf-8')

        result = handler.upload_image("test@example.com", image_data, "png")

        assert result is not None
        assert ".png" in result

    def test_upload_image_error(self, handler, mock_storage):
        """Should handle upload errors."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_blob.upload_from_string.side_effect = Exception("Upload failed")
        mock_bucket.blob.return_value = mock_blob

        fake_image = b"fake image"
        image_data = base64.b64encode(fake_image).decode('utf-8')

        result = handler.upload_image("test@example.com", image_data)

        assert result is None

    def test_get_user_image_count(self, handler, mock_storage):
        """Should count user images."""
        _, _, mock_bucket = mock_storage

        # Create mock blobs with names (not ending with /)
        mock_blob1 = Mock()
        mock_blob1.name = "user_image/testuser/image1.jpg"
        mock_blob2 = Mock()
        mock_blob2.name = "user_image/testuser/image2.jpg"
        mock_blob3 = Mock()
        mock_blob3.name = "user_image/testuser/image3.jpg"

        mock_bucket.list_blobs.return_value = [mock_blob1, mock_blob2, mock_blob3]

        count = handler.get_user_image_count("test@example.com")

        assert count == 3

    def test_get_user_image_count_no_images(self, handler, mock_storage):
        """Should return 0 when no images exist."""
        _, _, mock_bucket = mock_storage
        mock_bucket.list_blobs.return_value = []

        count = handler.get_user_image_count("test@example.com")

        assert count == 0

    def test_get_user_image_count_with_folder(self, handler, mock_storage):
        """Should exclude folders (names ending with /)."""
        _, _, mock_bucket = mock_storage

        # Create mock blobs - some are folders
        mock_blob1 = Mock()
        mock_blob1.name = "user_image/testuser/image1.jpg"
        mock_folder = Mock()
        mock_folder.name = "user_image/testuser/subfolder/"
        mock_blob2 = Mock()
        mock_blob2.name = "user_image/testuser/image2.jpg"

        mock_bucket.list_blobs.return_value = [mock_blob1, mock_folder, mock_blob2]

        count = handler.get_user_image_count("test@example.com")

        # Should only count files, not folders
        assert count == 2

    def test_get_recent_images(self, handler, mock_storage):
        """Should retrieve recent images."""
        _, _, mock_bucket = mock_storage
        from datetime import datetime

        # Create mock blobs with names and time_created
        mock_blob1 = Mock()
        mock_blob1.name = "user_image/testuser/testuser_20241210_120000.jpg"
        mock_blob1.time_created = datetime(2024, 12, 10, 12, 0, 0)

        mock_blob2 = Mock()
        mock_blob2.name = "user_image/testuser/testuser_20241209_120000.jpg"
        mock_blob2.time_created = datetime(2024, 12, 9, 12, 0, 0)

        mock_bucket.list_blobs.return_value = [mock_blob1, mock_blob2]

        images = handler.get_recent_images("test@example.com", limit=2)

        assert isinstance(images, list)
        assert len(images) == 2

    def test_get_recent_images_limit(self, handler, mock_storage):
        """Should respect limit parameter."""
        _, _, mock_bucket = mock_storage
        from datetime import datetime

        # Create 5 mock blobs
        mock_blobs = []
        for i in range(5):
            blob = Mock()
            blob.name = f"user_image/testuser/image{i}.jpg"
            blob.time_created = datetime(2024, 12, i+1, 12, 0, 0)
            mock_blobs.append(blob)

        mock_bucket.list_blobs.return_value = mock_blobs

        images = handler.get_recent_images("test@example.com", limit=3)

        # Should only return 3 images
        assert len(images) == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
