"""
Unit tests for weather_utils.py
Tests weather-based skincare advice generation.
"""

import pytest

from agent.personalization.weather_utils import generate_weather_advice


class TestGenerateWeatherAdvice:
    """Test weather-based skincare advice generation."""

    def test_hot_weather_english(self):
        """Should generate hot weather advice in English."""
        advice = generate_weather_advice(
            temperature=35.0,
            humidity=50,
            uv_index=4,
            weather_condition="Sunny",
            language="en"
        )

        assert "Hot weather" in advice
        assert "sun protection" in advice or "moisturizing" in advice

    def test_cold_weather_english(self):
        """Should generate cold weather advice in English."""
        advice = generate_weather_advice(
            temperature=5.0,
            humidity=40,
            uv_index=2,
            weather_condition="Cloudy",
            language="en"
        )

        assert "Cold weather" in advice
        assert "moisturizing" in advice

    def test_low_humidity_english(self):
        """Should generate low humidity advice in English."""
        advice = generate_weather_advice(
            temperature=20.0,
            humidity=25,
            uv_index=3,
            weather_condition="Clear",
            language="en"
        )

        assert "Low humidity" in advice
        assert "hydrating" in advice or "serum" in advice

    def test_high_humidity_english(self):
        """Should generate high humidity advice in English."""
        advice = generate_weather_advice(
            temperature=28.0,
            humidity=75,
            uv_index=5,
            weather_condition="Humid",
            language="en"
        )

        assert "High humidity" in advice
        assert "lightweight" in advice

    def test_strong_uv_english(self):
        """Should generate strong UV advice in English."""
        advice = generate_weather_advice(
            temperature=25.0,
            humidity=50,
            uv_index=8,
            weather_condition="Sunny",
            language="en"
        )

        assert "Strong UV" in advice or "UV" in advice
        assert "sunscreen" in advice

    def test_moderate_uv_english(self):
        """Should generate moderate UV advice in English."""
        advice = generate_weather_advice(
            temperature=22.0,
            humidity=45,
            uv_index=4,
            weather_condition="Partly Cloudy",
            language="en"
        )

        assert "Moderate UV" in advice or "UV" in advice
        assert "sunscreen" in advice

    def test_hot_weather_chinese(self):
        """Should generate hot weather advice in Chinese."""
        advice = generate_weather_advice(
            temperature=33.0,
            humidity=55,
            uv_index=7,
            weather_condition="晴天",
            language="zh"
        )

        assert "高温" in advice or "🌡️" in advice
        assert "保湿" in advice or "防晒" in advice

    def test_cold_weather_chinese(self):
        """Should generate cold weather advice in Chinese."""
        advice = generate_weather_advice(
            temperature=8.0,
            humidity=35,
            uv_index=1,
            weather_condition="阴天",
            language="zh"
        )

        assert "寒冷" in advice or "❄️" in advice
        assert "保湿" in advice

    def test_low_humidity_chinese(self):
        """Should generate low humidity advice in Chinese."""
        advice = generate_weather_advice(
            temperature=18.0,
            humidity=20,
            uv_index=3,
            weather_condition="晴",
            language="zh"
        )

        assert "低湿度" in advice or "💧" in advice
        assert "保湿" in advice or "精华" in advice

    def test_high_humidity_chinese(self):
        """Should generate high humidity advice in Chinese."""
        advice = generate_weather_advice(
            temperature=30.0,
            humidity=80,
            uv_index=5,
            weather_condition="潮湿",
            language="zh"
        )

        assert "高湿度" in advice or "💦" in advice
        assert "清爽" in advice

    def test_strong_uv_chinese(self):
        """Should generate strong UV advice in Chinese."""
        advice = generate_weather_advice(
            temperature=27.0,
            humidity=50,
            uv_index=9,
            weather_condition="晴天",
            language="zh"
        )

        assert "紫外线" in advice
        assert "防晒" in advice

    def test_normal_conditions_english(self):
        """Should generate basic advice for normal conditions in English."""
        advice = generate_weather_advice(
            temperature=20.0,
            humidity=50,
            uv_index=2,
            weather_condition="Partly Cloudy",
            language="en"
        )

        assert "basic skincare routine" in advice or "skincare" in advice

    def test_normal_conditions_chinese(self):
        """Should generate basic advice for normal conditions in Chinese."""
        advice = generate_weather_advice(
            temperature=22.0,
            humidity=55,
            uv_index=2,
            weather_condition="多云",
            language="zh"
        )

        assert "基础护肤" in advice or "routine" in advice

    def test_combined_extreme_conditions(self):
        """Should handle multiple extreme conditions."""
        advice = generate_weather_advice(
            temperature=35.0,
            humidity=20,
            uv_index=10,
            weather_condition="Sunny",
            language="en"
        )

        # Should include advice for all three conditions
        assert "Hot weather" in advice or "temperature" in advice
        assert "Low humidity" in advice or "humidity" in advice
        assert "UV" in advice

    def test_output_format(self):
        """Should return properly formatted string."""
        advice = generate_weather_advice(
            temperature=25.0,
            humidity=60,
            uv_index=5,
            weather_condition="Clear",
            language="en"
        )

        # Should end with period
        assert advice.endswith(".")
        # Should contain period separators between advice parts
        assert isinstance(advice, str)
        assert len(advice) > 0

    def test_boundary_values_temperature(self):
        """Should handle temperature boundary values correctly."""
        # Just above hot threshold (30°C)
        advice_hot = generate_weather_advice(31.0, 50, 5, "Sunny", "en")
        assert "Hot weather" in advice_hot

        # Just at hot threshold
        advice_at_threshold = generate_weather_advice(30.0, 50, 5, "Sunny", "en")
        assert "Hot weather" not in advice_at_threshold

        # Just above cold threshold (10°C)
        advice_normal = generate_weather_advice(10.0, 50, 5, "Clear", "en")
        assert "Cold weather" not in advice_normal

        # Just below cold threshold
        advice_cold = generate_weather_advice(9.0, 50, 5, "Cloudy", "en")
        assert "Cold weather" in advice_cold

    def test_boundary_values_humidity(self):
        """Should handle humidity boundary values correctly."""
        # Just below low humidity threshold (30%)
        advice_low = generate_weather_advice(20.0, 29, 5, "Clear", "en")
        assert "Low humidity" in advice_low

        # Just above high humidity threshold (70%)
        advice_high = generate_weather_advice(20.0, 71, 5, "Humid", "en")
        assert "High humidity" in advice_high

    def test_boundary_values_uv_index(self):
        """Should handle UV index boundary values correctly."""
        # UV index at moderate threshold (3)
        advice_moderate = generate_weather_advice(20.0, 50, 3, "Clear", "en")
        assert "UV" in advice_moderate

        # UV index at strong threshold (6)
        advice_strong = generate_weather_advice(20.0, 50, 6, "Sunny", "en")
        assert "Strong UV" in advice_strong

        # UV index below moderate threshold
        advice_low = generate_weather_advice(20.0, 50, 2, "Cloudy", "en")
        # Should not have UV advice unless other conditions apply
        if "UV" in advice_low:
            pytest.fail("Should not have UV advice for low UV index")

    def test_invalid_language_defaults_to_english(self):
        """Should default to English for unsupported languages."""
        advice = generate_weather_advice(
            temperature=25.0,
            humidity=50,
            uv_index=5,
            weather_condition="Clear",
            language="fr"  # Unsupported language
        )

        # Should generate English advice
        assert any(english_word in advice for english_word in ["weather", "humidity", "UV", "skincare"])
        # Should not contain Chinese characters
        assert not any(char >= '\u4e00' and char <= '\u9fff' for char in advice)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
