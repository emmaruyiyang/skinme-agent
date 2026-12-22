"""
Unit tests for calendar_manager.py
Tests calendar event management.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import json

from agent.personalization.calendar_manager import CalendarManager


class TestCalendarManager:
    """Test CalendarManager class."""

    @pytest.fixture
    def mock_storage(self):
        """Mock GCS storage."""
        with patch('agent.personalization.calendar_manager.storage.Client') as mock_client:
            mock_storage_client = Mock()
            mock_bucket = Mock()
            mock_storage_client.bucket.return_value = mock_bucket
            mock_client.return_value = mock_storage_client
            yield mock_client, mock_storage_client, mock_bucket

    @pytest.fixture
    def manager(self, mock_storage):
        """Create CalendarManager instance."""
        return CalendarManager()

    def test_get_calendar_path_with_email(self, manager):
        """Should generate user path for email identifiers."""
        path = manager._get_calendar_path("test@example.com")
        assert "users/" in path
        assert "test@example.com" in path
        assert "calendar_events.json" in path

    def test_get_calendar_path_with_session_id(self, manager):
        """Should generate anonymous path for session IDs."""
        path = manager._get_calendar_path("session123")
        assert "anonymous/" in path
        assert "session123" in path
        assert "calendar_events.json" in path

    def test_save_events_success(self, manager, mock_storage):
        """Should save events successfully."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_bucket.blob.return_value = mock_blob

        events = [
            {"date": "2024-12-15", "title": "Meeting", "isOutdoor": False}
        ]

        result = manager.save_events("test@example.com", events)

        assert result is True
        mock_blob.upload_from_string.assert_called_once()

    def test_save_events_error(self, manager, mock_storage):
        """Should handle save errors gracefully."""
        _, _, mock_bucket = mock_storage
        mock_bucket.blob.side_effect = Exception("Storage error")

        events = [{"date": "2024-12-15", "title": "Test"}]
        result = manager.save_events("test@example.com", events)

        assert result is False

    def test_load_events_success(self, manager, mock_storage):
        """Should load events successfully."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_blob.exists.return_value = True

        events_data = [
            {"date": "2024-12-15", "title": "Meeting"},
            {"date": "2024-12-16", "title": "Workout"}
        ]
        mock_blob.download_as_text.return_value = json.dumps(events_data)
        mock_bucket.blob.return_value = mock_blob

        result = manager.load_events("test@example.com")

        assert len(result) == 2
        assert result[0]["title"] == "Meeting"

    def test_load_events_not_exists(self, manager, mock_storage):
        """Should return empty list when no events exist."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        mock_bucket.blob.return_value = mock_blob

        result = manager.load_events("test@example.com")

        assert result == []

    def test_load_events_error(self, manager, mock_storage):
        """Should handle load errors gracefully."""
        _, _, mock_bucket = mock_storage
        mock_bucket.blob.side_effect = Exception("Storage error")

        result = manager.load_events("test@example.com")

        assert result == []

    def test_get_calendar_context_summary_no_events(self, manager, mock_storage):
        """Should handle no events gracefully."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        mock_bucket.blob.return_value = mock_blob

        summary = manager.get_calendar_context_summary("test@example.com")

        assert isinstance(summary, str)

    def test_get_calendar_context_summary_with_events(self, manager, mock_storage):
        """Should generate summary for events."""
        _, _, mock_bucket = mock_storage
        mock_blob = Mock()
        mock_blob.exists.return_value = True

        # Create events for testing
        today = datetime.now().strftime("%Y-%m-%d")
        events_data = [
            {
                "date": today,
                "title": "Morning Run",
                "isOutdoor": True,
                "activityType": "outdoor"
            }
        ]
        mock_blob.download_as_text.return_value = json.dumps(events_data)
        mock_bucket.blob.return_value = mock_blob

        summary = manager.get_calendar_context_summary("test@example.com")

        assert isinstance(summary, str)
        # Should mention today's events
        assert "TODAY" in summary or "today" in summary.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
