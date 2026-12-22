"""
Unit tests for routing_agent.py
Tests the fast keyword-based routing logic for the skincare agent system.
"""

import pytest
from unittest.mock import Mock, patch

from agent.routing_agent import (
    classify_intent_fast,
    _extract_user_for_history,
    route_and_process
)


class TestClassifyIntentFast:
    """Test the fast keyword-based intent classification."""

    def test_empty_input_no_image(self):
        """Empty text without image should return 'none'."""
        result = classify_intent_fast("", has_image=False)
        assert result == "none"

    def test_empty_input_with_image(self):
        """Empty text with image should return 'both' (analyze + recommend)."""
        result = classify_intent_fast("", has_image=True)
        assert result == "both"

    def test_product_recommendation_keywords(self):
        """Explicit product keywords should route to 'recommendation'."""
        test_cases = [
            "Can you recommend a product for dry skin?",
            "I need product recommendations",
            "What products should I use?",
            "Suggest some products",
            "recommend product for acne",
        ]
        for text in test_cases:
            result = classify_intent_fast(text, has_image=False)
            assert result == "recommendation", f"Failed for: {text}"

    def test_analysis_only_keywords(self):
        """Skin concern description without product request should route to 'analysis_only'."""
        test_cases = [
            "I have dry skin and wrinkles",
            "My skin is oily and has acne",
        ]
        for text in test_cases:
            result = classify_intent_fast(text, has_image=False)
            assert result == "analysis_only", f"Failed for: {text}"

    def test_general_skin_mention_without_concern(self):
        """General skin questions without specific concern keywords return 'none'."""
        test_cases = [
            "Tell me about my skin condition",
        ]
        for text in test_cases:
            result = classify_intent_fast(text, has_image=False)
            assert result == "none", f"Failed for: {text}"

    def test_image_history_request(self):
        """Request for image history should route to 'image_history'."""
        test_cases = [
            "Show me my image history",
            "Display my picture history",
            "image history user123",
            "show my photo history",
        ]
        for text in test_cases:
            result = classify_intent_fast(text, has_image=False)
            assert result == "image_history", f"Failed for: {text}"

    def test_progress_without_history_keyword(self):
        """Progress mention without 'history' keyword returns 'none'."""
        # "Can I see my photo progress?" doesn't have "history" keyword
        result = classify_intent_fast("Can I see my photo progress?", has_image=False)
        assert result == "none"

    def test_general_chat(self):
        """General conversation should return 'none'."""
        test_cases = [
            "Hello, how are you?",
            "What's the weather like?",
            "Thanks for your help!",
        ]
        for text in test_cases:
            result = classify_intent_fast(text, has_image=False)
            assert result == "none", f"Failed for: {text}"

    def test_case_insensitivity(self):
        """Routing should be case-insensitive."""
        assert classify_intent_fast("RECOMMEND PRODUCT", has_image=False) == "recommendation"
        assert classify_intent_fast("dry skin", has_image=False) == "analysis_only"
        assert classify_intent_fast("IMAGE HISTORY", has_image=False) == "image_history"


class TestExtractUserForHistory:
    """Test user token extraction from history requests."""

    def test_extract_user_from_history_request(self):
        """Should extract user identifier from 'history <user>' pattern."""
        assert _extract_user_for_history("image history user123") == "user123"
        assert _extract_user_for_history("show history abc-def-456") == "abc-def-456"
        assert _extract_user_for_history("HISTORY TestUser") == "TestUser"

    def test_no_user_in_request(self):
        """Should return None if no user identifier found."""
        assert _extract_user_for_history("show image history") is None
        assert _extract_user_for_history("history") is None

    def test_empty_or_none_input(self):
        """Should handle empty or None input gracefully."""
        assert _extract_user_for_history(None) is None
        assert _extract_user_for_history("") is None


class TestRouteAndProcess:
    """Test the routing and processing logic."""

    @patch('agent.routing_agent.analyze_skin')
    @patch('agent.routing_agent.recommend_products')
    def test_route_recommendation(self, mock_recommend, mock_analyze):
        """Should call both analysis and recommendation for product requests."""
        mock_analyze.return_value = {"condition": "dry skin"}
        mock_recommend.return_value = {"products": ["Moisturizer A", "Moisturizer B"]}

        user_input = "Can you recommend a product for dry skin?"
        result = route_and_process(user_input, user_image=None)

        # Verify both were called (recommendation needs analysis first)
        mock_analyze.assert_called_once()
        mock_recommend.assert_called_once()

        assert result["agent_type"] == "recommendation"
        assert "products" in result

    @patch('agent.routing_agent.analyze_skin')
    def test_route_analysis_only(self, mock_analyze):
        """Should call only analysis for skin concern without product request."""
        mock_analyze.return_value = {"condition": "oily skin", "concerns": ["acne"]}

        user_input = "I have oily skin with acne"
        result = route_and_process(user_input, user_image=None)

        # Verify only analysis was called
        mock_analyze.assert_called_once()

        assert result["agent_type"] == "analysis"
        assert "condition" in result

    @patch('agent.routing_agent.analyze_user_image_history')
    def test_route_image_history(self, mock_history):
        """Should call image history agent for history requests."""
        mock_history.return_value = {"images": [{"date": "2024-01-01", "url": "test.jpg"}]}

        user_input = "Show me image history user456"
        result = route_and_process(user_input, user_image=None)

        # Verify history agent was called
        mock_history.assert_called_once()
        assert result["agent_type"] == "image_history"
        assert "images" in result

    def test_route_none_intent(self):
        """Should return no agent for general chat."""
        user_input = "Hello, how are you?"
        result = route_and_process(user_input, user_image=None)

        assert result["agent_type"] is None

    @patch('agent.routing_agent.analyze_skin')
    @patch('agent.routing_agent.recommend_products')
    def test_route_with_image(self, mock_recommend, mock_analyze):
        """Should process image uploads appropriately."""
        mock_analyze.return_value = {"condition": "combination skin"}
        mock_recommend.return_value = {"products": ["Product A"]}

        user_input = "I have acne"
        mock_image = Mock()  # Simulated image

        result = route_and_process(user_input, user_image=mock_image)

        # With image and concern, should do both
        mock_analyze.assert_called_once()
        mock_recommend.assert_called_once()
        assert result["agent_type"] == "recommendation"


class TestIntegrationScenarios:
    """Test realistic end-to-end scenarios."""

    @patch('agent.routing_agent.analyze_skin')
    @patch('agent.routing_agent.recommend_products')
    def test_scenario_user_uploads_image_with_concern(self, mock_recommend, mock_analyze):
        """User uploads image with skin concern."""
        mock_analyze.return_value = {"condition": "combination", "concerns": ["dark spots"]}
        mock_recommend.return_value = {"products": ["Vitamin C Serum"]}

        user_input = "I have dark spots"
        mock_image = Mock()

        result = route_and_process(user_input, user_image=mock_image)

        # Both agents should be called
        assert mock_analyze.called
        assert result["agent_type"] == "recommendation"

    @patch('agent.routing_agent.analyze_skin')
    @patch('agent.routing_agent.recommend_products')
    def test_scenario_explicit_product_request(self, mock_recommend, mock_analyze):
        """User explicitly asks for product recommendations."""
        mock_analyze.return_value = {"condition": "sensitive skin"}
        mock_recommend.return_value = {
            "products": [
                {"name": "CeraVe Cleanser"},
                {"name": "La Roche-Posay Cleanser"}
            ]
        }

        user_input = "Can you recommend product for sensitive skin?"
        result = route_and_process(user_input, user_image=None)

        assert result["agent_type"] == "recommendation"
        assert "products" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
