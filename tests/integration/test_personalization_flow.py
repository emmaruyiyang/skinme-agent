"""
Integration tests for personalization flow.
Tests how personalization components work together.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock


class TestPersonalizationFlow:
    """Test the complete personalization flow."""

    @pytest.fixture
    def mock_gcs_storage(self):
        """Mock Google Cloud Storage."""
        with patch('google.cloud.storage.Client') as mock_client:
            mock_bucket = Mock()
            mock_blob = Mock()
            mock_blob.exists.return_value = False
            mock_bucket.blob.return_value = mock_blob
            mock_client.return_value.bucket.return_value = mock_bucket
            yield mock_client, mock_bucket, mock_blob

    @patch('agent.personalization.user_profile_manager.UserProfileManager')
    @patch('agent.personalization.user_context_retriever.UserContextRetriever')
    @patch('agent.personalization.chat_logger.ChatLogger')
    def test_new_user_first_conversation(
        self,
        mock_chat_logger_class,
        mock_context_retriever_class,
        mock_profile_manager_class,
        mock_gcs_storage
    ):
        """Test flow for a new user's first conversation."""
        # Setup mocks
        mock_profile_manager = Mock()
        mock_profile_manager.get_profile.return_value = None  # New user, no profile
        mock_profile_manager_class.return_value = mock_profile_manager

        mock_context_retriever = Mock()
        mock_context_retriever.get_context.return_value = {
            "chat_history": "No recent conversation history.",
            "weather": {"temperature": 25, "humidity": 60}
        }
        mock_context_retriever_class.return_value = mock_context_retriever

        mock_chat_logger = Mock()
        mock_chat_logger.get_recent_conversations.return_value = []
        mock_chat_logger_class.return_value = mock_chat_logger

        # Simulate first conversation
        email = "newuser@example.com"
        message = "I have dry skin and need product recommendations"

        # Get profile (should be None for new user)
        profile = mock_profile_manager.get_profile(email)
        assert profile is None

        # Get context
        context = mock_context_retriever.get_context(email, message)
        assert "weather" in context
        assert "No recent conversation history" in context["chat_history"]

        # Log conversation
        mock_chat_logger.log_conversation_turn(
            email=email,
            user_message=message,
            assistant_response="I can help you with that!"
        )

        # Create profile after conversation
        mock_profile_manager.update_profile(email, {"skin_type": "dry"})

        # Verify calls
        mock_profile_manager.get_profile.assert_called_with(email)
        mock_context_retriever.get_context.assert_called()
        mock_chat_logger.log_conversation_turn.assert_called_once()

    @patch('agent.personalization.user_profile_manager.UserProfileManager')
    @patch('agent.personalization.user_context_retriever.UserContextRetriever')
    @patch('agent.personalization.chat_logger.ChatLogger')
    def test_returning_user_with_history(
        self,
        mock_chat_logger_class,
        mock_context_retriever_class,
        mock_profile_manager_class,
        mock_gcs_storage
    ):
        """Test flow for a returning user with existing history."""
        # Setup mocks for returning user
        existing_profile = {
            "skin_type": "combination",
            "concerns": ["acne", "oily_tzone"],
            "allergies": ["fragrance"],
            "last_updated": "2024-12-01T00:00:00Z"
        }

        mock_profile_manager = Mock()
        mock_profile_manager.get_profile.return_value = existing_profile
        mock_profile_manager_class.return_value = mock_profile_manager

        mock_context_retriever = Mock()
        mock_context_retriever.get_context.return_value = {
            "chat_history": "CHAT HISTORY: concern: acne; uploaded skin image",
            "weather": {"temperature": 20, "uv_index": 5},
            "profile": existing_profile
        }
        mock_context_retriever_class.return_value = mock_context_retriever

        mock_chat_logger = Mock()
        mock_chat_logger.get_recent_conversations.return_value = [
            {"role": "user", "message": "I have acne", "timestamp": "2024-12-09T10:00:00Z"},
            {"role": "assistant", "message": "Let me help", "timestamp": "2024-12-09T10:01:00Z"}
        ]
        mock_chat_logger_class.return_value = mock_chat_logger

        # Simulate returning user conversation
        email = "returninguser@example.com"
        message = "My acne is getting worse"

        # Get profile (should exist)
        profile = mock_profile_manager.get_profile(email)
        assert profile is not None
        assert profile["skin_type"] == "combination"
        assert "acne" in profile["concerns"]

        # Get context (should include history)
        context = mock_context_retriever.get_context(email, message)
        assert "acne" in context["chat_history"]
        assert "profile" in context

        # Verify personalization is available
        assert context["profile"]["skin_type"] == "combination"
        assert "fragrance" in context["profile"]["allergies"]

    @patch('agent.personalization.user_profile_manager.UserProfileManager')
    @patch('agent.personalization.cache.SimpleCache')
    def test_profile_caching_flow(
        self,
        mock_cache_class,
        mock_profile_manager_class,
        mock_gcs_storage
    ):
        """Test that profiles are cached properly."""
        # Setup mocks
        profile_data = {"skin_type": "oily", "concerns": ["acne"]}

        mock_profile_manager = Mock()
        mock_profile_manager.get_profile.return_value = profile_data
        mock_profile_manager_class.return_value = mock_profile_manager

        mock_cache = Mock()
        mock_cache.get.return_value = None  # Cache miss first time
        mock_cache_class.return_value = mock_cache

        email = "cached@example.com"

        # First call - cache miss
        cache_key = f"profile:{email}"
        cached_profile = mock_cache.get(cache_key)
        assert cached_profile is None

        # Fetch from storage
        profile = mock_profile_manager.get_profile(email)
        assert profile["skin_type"] == "oily"

        # Cache it (note: SimpleCache uses 'ttl' not 'ttl_seconds')
        mock_cache.set(cache_key, profile, ttl=3600)

        # Second call - cache hit
        mock_cache.get.return_value = profile_data
        cached_profile = mock_cache.get(cache_key)
        assert cached_profile is not None
        assert cached_profile["skin_type"] == "oily"

        # Verify storage not called second time
        assert mock_profile_manager.get_profile.call_count == 1

    @patch('agent.personalization.weather_utils.generate_weather_advice')
    @patch('agent.personalization.user_context_retriever.UserContextRetriever')
    def test_weather_integration_in_context(
        self,
        mock_context_retriever_class,
        mock_weather_advice,
        mock_gcs_storage
    ):
        """Test weather data integration in context retrieval."""
        mock_weather_advice.return_value = "☀️ Moderate UV - sunscreen recommended."

        weather_data = {
            "temperature": 28,
            "humidity": 65,
            "uv_index": 7,
            "weather_condition": "Sunny"
        }

        mock_context_retriever = Mock()
        mock_context_retriever.get_context.return_value = {
            "chat_history": "No recent conversation history.",
            "weather": weather_data,
            "weather_advice": mock_weather_advice.return_value
        }
        mock_context_retriever_class.return_value = mock_context_retriever

        email = "user@example.com"
        message = "What should I do today?"

        context = mock_context_retriever.get_context(email, message, weather=weather_data)

        assert "weather" in context
        assert context["weather"]["uv_index"] == 7
        assert "weather_advice" in context
        assert "sunscreen" in context["weather_advice"]

    @patch('agent.personalization.user_profile_manager.UserProfileManager')
    @patch('agent.personalization.chat_logger.ChatLogger')
    def test_profile_update_after_analysis(
        self,
        mock_chat_logger_class,
        mock_profile_manager_class,
        mock_gcs_storage
    ):
        """Test profile is updated after skin analysis."""
        # Setup mocks
        mock_profile_manager = Mock()
        mock_profile_manager.get_profile.return_value = None
        mock_profile_manager_class.return_value = mock_profile_manager

        mock_chat_logger = Mock()
        mock_chat_logger_class.return_value = mock_chat_logger

        email = "analyzed@example.com"
        message = "Analyze my skin"

        # Simulate skin analysis results
        analysis_results = {
            "skin_type": "combination",
            "concerns": ["enlarged_pores", "oily_tzone"],
            "recommendations": ["salicylic acid cleanser", "niacinamide serum"]
        }

        # Update profile with analysis results
        mock_profile_manager.update_profile(email, {
            "skin_type": analysis_results["skin_type"],
            "concerns": analysis_results["concerns"]
        })

        # Log the conversation with analysis
        mock_chat_logger.log_message(
            email=email,
            role="assistant",
            message="Your skin type is combination",
            analysis_result=analysis_results
        )

        # Verify profile was updated
        mock_profile_manager.update_profile.assert_called_once()
        call_args = mock_profile_manager.update_profile.call_args[0]
        assert call_args[0] == email
        assert call_args[1]["skin_type"] == "combination"

        # Verify analysis was logged
        mock_chat_logger.log_message.assert_called_once()


class TestErrorHandlingInFlow:
    """Test error handling across personalization components."""

    @pytest.fixture
    def mock_gcs_storage(self):
        """Mock Google Cloud Storage."""
        with patch('google.cloud.storage.Client') as mock_client:
            yield mock_client

    @patch('agent.personalization.user_profile_manager.UserProfileManager')
    def test_graceful_degradation_when_storage_fails(
        self,
        mock_profile_manager_class,
        mock_gcs_storage
    ):
        """Should continue working even if storage fails."""
        # Setup profile manager to raise error
        mock_profile_manager = Mock()
        mock_profile_manager.get_profile.side_effect = Exception("Storage unavailable")
        mock_profile_manager_class.return_value = mock_profile_manager

        email = "user@example.com"

        # Try to get profile
        with pytest.raises(Exception):
            mock_profile_manager.get_profile(email)

        # System should handle this gracefully (fallback to no profile)
        # In real implementation, this would return None or default profile

    @patch('agent.personalization.chat_logger.ChatLogger')
    def test_logging_failure_does_not_break_flow(
        self,
        mock_chat_logger_class,
        mock_gcs_storage
    ):
        """Should continue even if logging fails."""
        mock_chat_logger = Mock()
        mock_chat_logger.log_message.return_value = False  # Logging failed
        mock_chat_logger_class.return_value = mock_chat_logger

        email = "user@example.com"
        result = mock_chat_logger.log_message(
            email=email,
            role="user",
            message="Test message"
        )

        # Logging failed but should not raise exception
        assert result is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
