"""
Unit tests for analysis_agent.py
Tests parsing functionality.
"""

import pytest
from agent.analysis_agent import parse_response


class TestParseResponse:
    """Test parse_response function."""

    def test_parse_response_basic(self):
        """Should parse a basic response with ingredients."""
        text = """
        PRIMARY:
        - hyaluronic acid
        - niacinamide

        SECONDARY:
        - vitamin c
        - peptides

        AVOID:
        - alcohol
        - fragrance
        """

        result = parse_response(text, condition="dry skin")

        assert isinstance(result, dict)
        assert "primary_ingredients" in result
        assert "secondary_ingredients" in result
        assert "avoid_ingredients" in result
        assert result["condition"] == "dry skin"

    def test_parse_response_with_weather(self):
        """Should include weather context when provided."""
        text = """
        PRIMARY:
        - sunscreen

        SECONDARY:
        - moisturizer

        AVOID:
        - harsh cleansers
        """

        result = parse_response(text, condition="normal", weather_context_extracted="High UV - use SPF 50+")

        assert isinstance(result, dict)
        assert result["weather_context"] == "High UV - use SPF 50+"

    def test_parse_response_minimal(self):
        """Should handle minimal response."""
        text = "PRIMARY:\n- moisturizer"

        result = parse_response(text, condition="sensitive")

        assert isinstance(result, dict)
        assert result["condition"] == "sensitive"
        assert "primary_ingredients" in result

    def test_parse_response_empty_sections(self):
        """Should handle empty sections."""
        text = ""

        result = parse_response(text, condition="acne")

        assert isinstance(result, dict)
        assert result["condition"] == "acne"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
