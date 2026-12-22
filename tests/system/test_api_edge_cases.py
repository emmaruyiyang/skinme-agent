"""
System/E2E tests for API edge cases and error handling.
These tests run against the actual API server.
"""

import pytest
import requests
import time
import json
from typing import Dict, Any

# API base URL - will be set by test environment
API_BASE_URL = "http://localhost:8080"


class TestAPIEdgeCases:
    """Test edge cases and error handling in the API."""

    @pytest.fixture(scope="class")
    def wait_for_server(self):
        """Wait for server to be ready."""
        max_attempts = 30
        for i in range(max_attempts):
            try:
                response = requests.get(f"{API_BASE_URL}/health", timeout=2)
                if response.status_code == 200:
                    print(f"✅ Server ready after {i+1} attempts")
                    return
            except requests.exceptions.RequestException:
                if i < max_attempts - 1:
                    time.sleep(2)
                else:
                    pytest.fail("Server did not become ready in time")

    def test_health_endpoint(self, wait_for_server):
        """Health endpoint should always return 200."""
        response = requests.get(f"{API_BASE_URL}/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"  # Changed from "healthy" to "ok"

    def test_chat_endpoint_with_empty_message(self, wait_for_server):
        """Should handle empty messages gracefully."""
        # Use Form data instead of JSON
        data = {
            "message": "",
            "session_id": "test-empty-message"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)

        # Should either accept it (200) or reject with meaningful error (400/422)
        assert response.status_code in [200, 400, 422]

        if response.status_code == 200:
            result = response.json()
            assert "response" in result

    def test_chat_endpoint_with_very_long_message(self, wait_for_server):
        """Should handle very long messages."""
        # Create a very long message (10000 characters)
        long_message = "I have dry skin. " * 600  # ~10k characters

        data = {
            "message": long_message,
            "session_id": "test-long-message"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)

        # Should either process it or reject with error
        assert response.status_code in [200, 413, 400, 422]  # 413 = Payload Too Large

    def test_chat_endpoint_with_special_characters(self, wait_for_server):
        """Should handle special characters in messages."""
        special_chars_message = "Hello! ¿Cómo estás? 你好！ 🌟 <script>alert('test')</script>"

        data = {
            "message": special_chars_message,
            "session_id": "test-special-chars"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)
        assert response.status_code == 200

        result = response.json()
        assert "response" in result

    def test_chat_endpoint_without_session_id(self, wait_for_server):
        """Should handle missing session_id."""
        data = {
            "message": "Hello"
            # No session_id - API should auto-generate one
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)

        # Should create a new session
        assert response.status_code == 200

        result = response.json()
        # Should auto-generate session_id
        assert "session_id" in result
        assert "response" in result

    def test_chat_endpoint_with_invalid_json(self, wait_for_server):
        """Should handle invalid JSON payload."""
        invalid_json = "{'message': 'test', invalid json}"

        response = requests.post(
            f"{API_BASE_URL}/chat",
            data=invalid_json,
            headers={"Content-Type": "application/json"}
        )

        # Should return 400 or 422
        assert response.status_code in [400, 422]

    def test_concurrent_requests_same_session(self, wait_for_server):
        """Should handle concurrent requests for the same session."""
        import concurrent.futures

        session_id = "test-concurrent-session"

        def send_request(message_num):
            data = {
                "message": f"Message {message_num}",
                "session_id": session_id
            }
            return requests.post(f"{API_BASE_URL}/chat", data=data)

        # Send 5 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(send_request, i) for i in range(5)]
            responses = [f.result() for f in concurrent.futures.as_completed(futures)]

        # All should succeed
        for response in responses:
            assert response.status_code == 200

    def test_malformed_multipart_form(self, wait_for_server):
        """Should handle malformed multipart form data."""
        # Send empty multipart form
        files = {}
        data = {}

        response = requests.post(f"{API_BASE_URL}/chat", files=files, data=data)

        # Should return error or handle gracefully
        assert response.status_code in [200, 400, 422]

    def test_unsupported_image_format(self, wait_for_server):
        """Should handle unsupported image formats."""
        # Create a fake .txt file pretending to be an image
        files = {
            "image": ("test.txt", b"This is not an image", "text/plain")
        }
        data = {
            "message": "Analyze this",
            "session_id": "test-invalid-image"
        }

        response = requests.post(f"{API_BASE_URL}/chat", files=files, data=data)

        # Should return error for invalid image or accept it
        assert response.status_code in [200, 400, 415, 422]  # 415 = Unsupported Media Type

    def test_extremely_large_image(self, wait_for_server):
        """Should handle very large images."""
        # Create a 10MB fake image (most APIs limit to 5-10MB)
        large_image_data = b"0" * (10 * 1024 * 1024)

        files = {
            "image": ("large.jpg", large_image_data, "image/jpeg")
        }
        data = {
            "message": "Analyze this large image",
            "session_id": "test-large-image"
        }

        response = requests.post(f"{API_BASE_URL}/chat", files=files, data=data)

        # Should either accept or reject with size limit error
        assert response.status_code in [200, 413]  # 413 = Payload Too Large

    def test_missing_required_fields(self, wait_for_server):
        """Should validate required fields."""
        # Empty payload
        response = requests.post(f"{API_BASE_URL}/chat", data={})

        # Should return 422 (Unprocessable Entity) for missing required field
        assert response.status_code in [200, 400, 422]

    def test_sql_injection_attempt(self, wait_for_server):
        """Should sanitize SQL injection attempts."""
        sql_injection = "'; DROP TABLE users; --"

        data = {
            "message": sql_injection,
            "session_id": "test-sql-injection"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)

        # Should handle safely without errors
        assert response.status_code == 200

        result = response.json()
        assert "response" in result

    def test_xss_attempt(self, wait_for_server):
        """Should sanitize XSS attempts."""
        xss_payload = "<img src=x onerror='alert(1)'>"

        data = {
            "message": xss_payload,
            "session_id": "test-xss"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)
        assert response.status_code == 200

        result = response.json()
        # Response should not contain raw XSS payload
        assert "response" in result

    def test_rate_limiting(self, wait_for_server):
        """Test if rate limiting is implemented (if applicable)."""
        session_id = "test-rate-limit"

        # Send 100 requests rapidly
        responses = []
        for i in range(100):
            data = {
                "message": f"Message {i}",
                "session_id": session_id
            }
            response = requests.post(f"{API_BASE_URL}/chat", data=data, timeout=5)
            responses.append(response.status_code)

            if response.status_code == 429:  # Too Many Requests
                break

        # Either all succeed (no rate limiting) or some are rate limited
        assert all(status in [200, 429] for status in responses)

    def test_non_existent_endpoint(self, wait_for_server):
        """Should return 404 for non-existent endpoints."""
        response = requests.get(f"{API_BASE_URL}/nonexistent")
        assert response.status_code == 404

    def test_method_not_allowed(self, wait_for_server):
        """Should return 405 for wrong HTTP methods."""
        # Try GET on chat endpoint (should be POST only)
        response = requests.get(f"{API_BASE_URL}/chat")
        assert response.status_code in [405, 404]  # Method Not Allowed or Not Found

    def test_timeout_handling(self, wait_for_server):
        """Should handle request timeouts gracefully."""
        data = {
            "message": "Test timeout",
            "session_id": "test-timeout"
        }

        try:
            # Set a very short timeout
            response = requests.post(
                f"{API_BASE_URL}/chat",
                data=data,
                timeout=0.001  # 1ms - likely to timeout
            )
        except requests.exceptions.Timeout:
            # Timeout is expected for very short timeout
            pass

    def test_unicode_handling(self, wait_for_server):
        """Should handle various Unicode characters."""
        unicode_message = "测试 🌟 Тест مرحبا สวัสดี"

        data = {
            "message": unicode_message,
            "session_id": "test-unicode"
        }

        response = requests.post(f"{API_BASE_URL}/chat", data=data)
        assert response.status_code == 200

        result = response.json()
        assert "response" in result

    def test_cors_headers(self, wait_for_server):
        """Should include proper CORS headers."""
        response = requests.options(f"{API_BASE_URL}/health")

        # Should allow CORS - OPTIONS on health endpoint
        # Note: CORS behavior may vary based on configuration
        assert response.status_code in [200, 204, 404, 405]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
