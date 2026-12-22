"""
Unit tests for weather_context_manager.py
Tests weather context formatting.
"""

import pytest
from agent.personalization.weather_context_manager import format_weather_context


class TestFormatWeatherContext:
    """Test format_weather_context function."""

    def test_format_with_complete_data(self):
        """Should format complete weather data correctly."""
        weather_data = {
            "temperature": 25,
            "humidity": 60,
            "uv_index": 7,
            "weather_condition": "Sunny",
            "location": "Boston, MA"
        }

        result = format_weather_context(weather_data)

        assert "Temperature: 25°C" in result
        assert "Humidity: 60%" in result
        assert "UV Index: 7" in result
        assert "Condition: Sunny" in result
        assert "Boston, MA" in result

    def test_format_without_location(self):
        """Should format weather data without location."""
        weather_data = {
            "temperature": 20,
            "humidity": 50,
            "uv_index": 3,
            "weather_condition": "Cloudy"
        }

        result = format_weather_context(weather_data)

        assert "Temperature: 20°C" in result
        assert "Humidity: 50%" in result
        assert "Location:" not in result

    def test_format_with_alternative_keys(self):
        """Should handle alternative key names."""
        weather_data = {
            "temp_c": 30,
            "humidity": 70,
            "uvIndex": 9,
            "condition": "Clear"
        }

        result = format_weather_context(weather_data)

        assert "Temperature: 30°C" in result
        assert "UV Index: 9" in result

    def test_format_with_missing_uv(self):
        """Should handle missing UV index."""
        weather_data = {
            "temperature": 22,
            "humidity": 55,
            "weather_condition": "Partly Cloudy"
        }

        result = format_weather_context(weather_data)

        assert "UV Index: N/A" in result
        assert "Temperature: 22°C" in result

    def test_format_with_missing_condition(self):
        """Should handle missing condition."""
        weather_data = {
            "temperature": 18,
            "humidity": 45
        }

        result = format_weather_context(weather_data)

        assert "Condition: N/A" in result

    def test_format_with_none_input(self):
        """Should return empty string for None input."""
        result = format_weather_context(None)
        assert result == ""

    def test_format_with_empty_dict(self):
        """Should return empty string for empty dict."""
        result = format_weather_context({})
        assert result == ""

    def test_format_with_missing_essentials(self):
        """Should return empty string if temperature or humidity missing."""
        # Missing temperature
        weather_data = {"humidity": 60}
        result = format_weather_context(weather_data)
        assert result == ""

        # Missing humidity
        weather_data = {"temperature": 25}
        result = format_weather_context(weather_data)
        assert result == ""

    def test_format_includes_advice_prompt(self):
        """Should include skincare advice prompt."""
        weather_data = {
            "temperature": 25,
            "humidity": 60
        }

        result = format_weather_context(weather_data)

        assert "skincare advice" in result.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
