"""
Unit tests for chat_logger.py
Tests conversation logging functionality with mocked GCS.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import json

from agent.personalization.chat_logger import ChatLogger


class TestChatLogger:
    """Test ChatLogger functionality."""

    @pytest.fixture
    def mock_storage_client(self):
        """Create a mock GCS client."""
        with patch('agent.personalization.chat_logger.storage.Client') as mock_client:
            mock_bucket = Mock()
            mock_client.return_value.bucket.return_value = mock_bucket
            yield mock_client, mock_bucket

    @pytest.fixture
    def chat_logger(self, mock_storage_client):
        """Create ChatLogger instance with mocked storage."""
        _, mock_bucket = mock_storage_client
        logger = ChatLogger(bucket_name="test-bucket")
        logger.bucket = mock_bucket
        return logger

    def test_get_log_path_format(self, chat_logger):
        """Should generate correct GCS path for chat logs."""
        test_date = datetime(2024, 12, 15, 10, 30, 0)
        path = chat_logger._get_log_path("testuser", test_date)

        assert path == "user_chat_history/testuser/202412/chat_log_20241215.jsonl"

    def test_get_log_path_with_sanitized_username(self, chat_logger):
        """Should generate path with sanitized username."""
        # _get_log_path expects username to be already sanitized
        test_date = datetime(2024, 1, 5, 10, 30, 0)
        sanitized_username = "user_at_example_com"
        path = chat_logger._get_log_path(sanitized_username, test_date)

        assert "user_at_example_com" in path
        assert path == "user_chat_history/user_at_example_com/202401/chat_log_20240105.jsonl"

    def test_log_message_creates_new_file(self, chat_logger):
        """Should create new log file if it doesn't exist."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        result = chat_logger.log_message(
            email="test@example.com",
            role="user",
            message="Hello, I have dry skin",
            image_uploaded=False
        )

        assert result is True
        mock_blob.upload_from_string.assert_called_once()

        # Check uploaded content
        call_args = mock_blob.upload_from_string.call_args
        uploaded_content = call_args[0][0]

        # Should be valid JSONL
        log_entry = json.loads(uploaded_content.strip())
        assert log_entry["role"] == "user"
        assert log_entry["message"] == "Hello, I have dry skin"
        assert log_entry["image_uploaded"] is False

    def test_log_message_appends_to_existing_file(self, chat_logger):
        """Should append to existing log file."""
        mock_blob = Mock()
        mock_blob.exists.return_value = True

        # Existing content
        existing_log = {"timestamp": "2024-01-01T00:00:00Z", "role": "user", "message": "Previous message"}
        mock_blob.download_as_text.return_value = json.dumps(existing_log) + "\n"
        chat_logger.bucket.blob.return_value = mock_blob

        result = chat_logger.log_message(
            email="test@example.com",
            role="assistant",
            message="How can I help you?",
            image_uploaded=False
        )

        assert result is True

        # Check that new content includes both old and new
        call_args = mock_blob.upload_from_string.call_args
        uploaded_content = call_args[0][0]

        lines = uploaded_content.strip().split("\n")
        assert len(lines) == 2

        # First line should be existing
        assert json.loads(lines[0])["message"] == "Previous message"
        # Second line should be new
        assert json.loads(lines[1])["message"] == "How can I help you?"

    def test_log_message_with_analysis_result(self, chat_logger):
        """Should include analysis results in log entry."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        analysis = {"skin_type": "dry", "concerns": ["wrinkles", "dark spots"]}

        result = chat_logger.log_message(
            email="test@example.com",
            role="assistant",
            message="Your skin type is dry",
            analysis_result=analysis
        )

        assert result is True

        call_args = mock_blob.upload_from_string.call_args
        uploaded_content = call_args[0][0]
        log_entry = json.loads(uploaded_content.strip())

        assert "analysis" in log_entry
        assert log_entry["analysis"]["skin_type"] == "dry"

    def test_log_message_with_metadata(self, chat_logger):
        """Should include custom metadata in log entry."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        metadata = {"weather": {"temperature": 25, "uv_index": 7}}

        result = chat_logger.log_message(
            email="test@example.com",
            role="user",
            message="It's sunny today",
            metadata=metadata
        )

        assert result is True

        call_args = mock_blob.upload_from_string.call_args
        uploaded_content = call_args[0][0]
        log_entry = json.loads(uploaded_content.strip())

        assert "metadata" in log_entry
        assert log_entry["metadata"]["weather"]["temperature"] == 25

    def test_log_message_error_handling(self, chat_logger):
        """Should handle errors gracefully."""
        mock_blob = Mock()
        mock_blob.exists.side_effect = Exception("GCS error")
        chat_logger.bucket.blob.return_value = mock_blob

        result = chat_logger.log_message(
            email="test@example.com",
            role="user",
            message="Test message"
        )

        assert result is False

    def test_log_conversation_turn(self, chat_logger):
        """Should log both user message and assistant response."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        result = chat_logger.log_conversation_turn(
            email="test@example.com",
            user_message="I have acne",
            assistant_response="Let me help you with that",
            image_uploaded=True
        )

        assert result is True

        # Should have been called twice (user + assistant)
        assert mock_blob.upload_from_string.call_count == 2

    def test_get_recent_conversations_no_history(self, chat_logger):
        """Should return empty list if no conversation history."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        conversations = chat_logger.get_recent_conversations("test@example.com", days=7)

        assert conversations == []

    def test_get_recent_conversations_with_history(self, chat_logger):
        """Should retrieve and parse conversation history."""
        mock_blob = Mock()
        mock_blob.exists.return_value = True

        # Mock conversation log
        log_entries = [
            {"timestamp": "2024-12-10T10:00:00Z", "role": "user", "message": "Hello"},
            {"timestamp": "2024-12-10T10:01:00Z", "role": "assistant", "message": "Hi there!"}
        ]
        mock_content = "\n".join([json.dumps(entry) for entry in log_entries])
        mock_blob.download_as_text.return_value = mock_content

        chat_logger.bucket.blob.return_value = mock_blob

        conversations = chat_logger.get_recent_conversations("test@example.com", days=7)

        assert len(conversations) >= 2
        # Should be sorted by timestamp (most recent first)
        assert conversations[0]["timestamp"] >= conversations[1]["timestamp"]

    def test_get_recent_conversations_with_limit(self, chat_logger):
        """Should respect limit parameter."""
        mock_blob = Mock()
        mock_blob.exists.return_value = True

        # Mock 10 conversation entries
        log_entries = [
            {"timestamp": f"2024-12-10T10:{i:02d}:00Z", "role": "user", "message": f"Message {i}"}
            for i in range(10)
        ]
        mock_content = "\n".join([json.dumps(entry) for entry in log_entries])
        mock_blob.download_as_text.return_value = mock_content

        chat_logger.bucket.blob.return_value = mock_blob

        conversations = chat_logger.get_recent_conversations("test@example.com", days=7, limit=5)

        assert len(conversations) == 5

    def test_get_conversation_summary_no_history(self, chat_logger):
        """Should return default message if no history."""
        mock_blob = Mock()
        mock_blob.exists.return_value = False
        chat_logger.bucket.blob.return_value = mock_blob

        summary = chat_logger.get_conversation_summary("test@example.com")

        assert "No recent conversation history" in summary

    def test_get_conversation_summary_extracts_concerns(self, chat_logger):
        """Should extract skin concerns from conversation history."""
        # Mock get_recent_conversations to return conversation data
        log_entries = [
            {"timestamp": "2024-12-10T10:00:00Z", "role": "user", "message": "I have acne and dry skin"},
            {"timestamp": "2024-12-10T10:01:00Z", "role": "assistant", "message": "Let me help you"}
        ]

        with patch.object(chat_logger, 'get_recent_conversations', return_value=log_entries):
            summary = chat_logger.get_conversation_summary("test@example.com")

            assert "CHAT HISTORY" in summary
            assert "acne" in summary or "dry" in summary

    def test_get_conversation_summary_detects_allergies(self, chat_logger):
        """Should detect allergy mentions."""
        log_entries = [
            {"timestamp": "2024-12-10T10:00:00Z", "role": "user", "message": "I'm allergic to fragrance"},
        ]

        with patch.object(chat_logger, 'get_recent_conversations', return_value=log_entries):
            summary = chat_logger.get_conversation_summary("test@example.com")

            assert "mentioned" in summary or "allerg" in summary

    def test_get_conversation_summary_detects_image_upload(self, chat_logger):
        """Should detect image uploads."""
        log_entries = [
            {"timestamp": "2024-12-10T10:00:00Z", "role": "user", "message": "Check this", "image_uploaded": True},
        ]

        with patch.object(chat_logger, 'get_recent_conversations', return_value=log_entries):
            summary = chat_logger.get_conversation_summary("test@example.com")

            assert "uploaded" in summary or "image" in summary

    def test_get_conversation_summary_ignores_assistant_messages(self, chat_logger):
        """Should only extract info from USER messages, not assistant responses."""
        # Assistant mentions acne, but user didn't
        log_entries = [
            {"timestamp": "2024-12-10T10:00:00Z", "role": "user", "message": "Hello"},
            {"timestamp": "2024-12-10T10:01:00Z", "role": "assistant", "message": "You have acne"},
        ]

        with patch.object(chat_logger, 'get_recent_conversations', return_value=log_entries):
            summary = chat_logger.get_conversation_summary("test@example.com")

            # Should not extract "acne" from assistant message
            assert "No recent conversation history" in summary


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
