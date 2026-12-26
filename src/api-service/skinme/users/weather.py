"""
Weather-related utility functions for skincare advice.
"""

from typing import Any, Dict, Optional


def generate_weather_advice(
    temperature: float, humidity: int, uv_index: int, weather_condition: str, language: str = "en"
) -> str:
    """
    Generate simple rule-based skincare advice based on weather conditions.
    This is a simplified version that doesn't require Vertex AI.

    Args:
        temperature: Temperature in Celsius
        humidity: Humidity percentage (0-100)
        uv_index: UV index (0-11+)
        weather_condition: Current weather condition (e.g., "Sunny", "Cloudy")
        language: Language code ("en" or "zh")

    Returns:
        str: Weather-based skincare advice
    """
    advice_parts = []

    if language == "zh":
        # Chinese advice
        if temperature > 30:
            advice_parts.append("🌡️ 高温天气，加强保湿和防晒")
        elif temperature < 10:
            advice_parts.append("❄️ 寒冷天气，增强保湿防护")

        if humidity < 30:
            advice_parts.append("💧 低湿度环境，使用保湿精华")
        elif humidity > 70:
            advice_parts.append("💦 高湿度环境，使用清爽型产品")

        if uv_index >= 6:
            advice_parts.append("🌞 紫外线较强，务必涂抹防晒霜")
        elif uv_index >= 3:
            advice_parts.append("☀️ 紫外线中等，建议使用防晒产品")

        if not advice_parts:
            advice_parts.append("保持基础护肤routine")
    else:
        # English advice
        if temperature > 30:
            advice_parts.append("🌡️ Hot weather - boost moisturizing and sun protection")
        elif temperature < 10:
            advice_parts.append("❄️ Cold weather - enhance moisturizing protection")

        if humidity < 30:
            advice_parts.append("💧 Low humidity - use hydrating serum")
        elif humidity > 70:
            advice_parts.append("💦 High humidity - use lightweight products")

        if uv_index >= 6:
            advice_parts.append("🌞 Strong UV - apply sunscreen")
        elif uv_index >= 3:
            advice_parts.append("☀️ Moderate UV - sunscreen recommended")

        if not advice_parts:
            advice_parts.append("Maintain your basic skincare routine")

    return ". ".join(advice_parts) + "."


def format_weather_context(weather_data: Optional[Dict[str, Any]]) -> str:
    """
    Format weather data into context string for AI.

    Args:
        weather_data: Dictionary with temperature, humidity, uv_index, weather_condition

    Returns:
        Formatted weather context string or empty string if no data
    """
    if not weather_data:
        return ""

    # Extract weather parameters
    temp = weather_data.get("temperature")
    if temp is None:
        temp = weather_data.get("temp_c")
    if temp is None:
        temp = weather_data.get("temp")

    humidity = weather_data.get("humidity")

    uv_index = weather_data.get("uv_index")
    if uv_index is None:
        uv_index = weather_data.get("uvIndex")

    condition = weather_data.get("weather_condition")
    if not condition:
        condition = weather_data.get("condition", "")

    location = weather_data.get("location")

    # Skip if essential data is missing
    if temp is None or humidity is None:
        return ""

    location_str = f"Location: {location}\n" if location else ""

    context = f"""
Current Weather:
{location_str}- Temperature: {temp}°C
- Humidity: {humidity}%
- UV Index: {uv_index if uv_index else 'N/A'}
- Condition: {condition if condition else 'N/A'}

Please consider these weather conditions when providing skincare advice.
"""

    return context.strip()
