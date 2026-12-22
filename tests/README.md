# Tests Directory

This directory contains all automated tests for the SkinMe AI project.

## 📁 Directory Structure

```
tests/
├── unit/                          # Unit tests (isolated component testing)
│   ├── test_personalization_cache.py
│   ├── test_personalization_context_retriever.py
│   ├── test_personalization_profile_manager.py
│   ├── test_routing_agent.py      # NEW: Routing logic tests
│   ├── test_weather_utils.py      # NEW: Weather advice tests
│   ├── test_chat_logger.py        # NEW: Chat logging tests
│   └── test_utils.py
│
├── integration/                   # Integration tests (component interaction)
│   ├── test_api.py
│   └── test_personalization_flow.py  # NEW: End-to-end flow tests
│
├── system/                        # System tests (E2E, requires running server)
│   ├── test_system_api.py
│   └── test_api_edge_cases.py     # NEW: Edge cases & error handling
│
├── e2e/                          # End-to-end tests (placeholder)
│
├── conftest.py                   # Shared pytest fixtures
└── README.md                     # This file
```

## 🚀 Quick Start

### Prerequisites

```bash
# Make sure Docker is running
docker-compose up -d
```

### Run All Tests

```bash
# All tests with coverage
docker-compose run skincare-api pytest tests/ \
  --cov=src/api-service \
  --cov-report=term-missing \
  --cov-report=html
```

### Run by Test Type

```bash
# Unit tests only (fast, no external dependencies)
docker-compose run skincare-api pytest tests/unit/ -v

# Integration tests only
docker-compose run skincare-api pytest tests/integration/ -v

# System tests only (requires running server)
docker-compose exec skincare-api pytest tests/system/ -v
```

### Run Specific Test Files

```bash
# Routing agent tests
pytest tests/unit/test_routing_agent.py -v

# Weather utils tests
pytest tests/unit/test_weather_utils.py -v

# Chat logger tests
pytest tests/unit/test_chat_logger.py -v

# Personalization flow tests
pytest tests/integration/test_personalization_flow.py -v

# API edge cases tests
pytest tests/system/test_api_edge_cases.py -v
```

## 📊 Coverage Reports

### Generate HTML Coverage Report

```bash
docker-compose run skincare-api pytest tests/ \
  --cov=src/api-service \
  --cov-report=html:coverage-html

# Open in browser
open coverage-html/index.html
```

### Check Coverage Threshold

```bash
# Fail if coverage below 60%
docker-compose run skincare-api pytest tests/ \
  --cov=src/api-service \
  --cov-fail-under=60
```

## 🧪 Test Types Explained

### Unit Tests (`tests/unit/`)
- **Purpose:** Test individual components in isolation
- **Dependencies:** Mocked (no real GCS, no real APIs)
- **Speed:** Very fast (<1s per test)
- **When to run:** Before every commit

**Example:**
```python
def test_routing_classification():
    """Test that 'recommend product' routes to recommendation agent."""
    result = classify_intent_fast("Can you recommend a product?")
    assert result == "recommendation"
```

### Integration Tests (`tests/integration/`)
- **Purpose:** Test how components work together
- **Dependencies:** Some mocked, some real
- **Speed:** Medium (1-5s per test)
- **When to run:** Before PR, in CI

**Example:**
```python
def test_new_user_flow():
    """Test complete flow for new user's first conversation."""
    # Tests profile manager + context retriever + chat logger working together
```

### System Tests (`tests/system/`)
- **Purpose:** Test entire system end-to-end
- **Dependencies:** Real running server
- **Speed:** Slower (5-30s per test)
- **When to run:** Before merge, in CI

**Example:**
```python
def test_chat_with_image():
    """Test uploading image and getting analysis response."""
    response = requests.post(f"{API_URL}/chat", files={"image": image_file})
    assert response.status_code == 200
```

## 🔍 Running Tests Locally vs CI

### Local Development

```bash
# Quick feedback loop - unit tests only
pytest tests/unit/ -v --tb=short

# Before committing - all tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=src/api-service --cov-report=term
```

### CI Pipeline

The CI pipeline (`.github/workflows/ci.yml`) automatically runs:

1. **Build** - Docker image
2. **Lint** - Code quality checks
3. **Unit Tests** - All unit tests with coverage
4. **Integration Tests** - Component interaction tests
5. **System Tests** - E2E tests against running server
6. **Coverage Report** - Combined coverage (must be ≥60%)

## 🐛 Debugging Failed Tests

### View Full Error Output

```bash
# Show full traceback
pytest tests/unit/test_routing_agent.py -vv

# Show print statements
pytest tests/unit/test_routing_agent.py -v -s

# Stop at first failure
pytest tests/unit/ -x
```

### Run Single Test

```bash
# Run specific test function
pytest tests/unit/test_routing_agent.py::TestClassifyIntentFast::test_empty_input_no_image -v
```

### Debug with pdb

```python
# Add breakpoint in test
def test_something():
    import pdb; pdb.set_trace()
    # Test code here
```

Then run with `-s` flag:
```bash
pytest tests/unit/test_routing_agent.py::test_something -s
```

## 📝 Writing New Tests

### Unit Test Template

```python
"""
Unit tests for my_module.py
"""

import pytest
from src.agent.my_module import my_function


class TestMyFunction:
    """Test my_function behavior."""

    def test_normal_case(self):
        """Should handle normal input correctly."""
        result = my_function("normal input")
        assert result == "expected output"

    def test_edge_case(self):
        """Should handle edge cases."""
        result = my_function("")
        assert result is None

    def test_error_handling(self):
        """Should raise error for invalid input."""
        with pytest.raises(ValueError):
            my_function(None)
```

### Integration Test Template

```python
"""
Integration tests for feature X.
"""

import pytest
from unittest.mock import Mock, patch


class TestFeatureXFlow:
    """Test complete flow of feature X."""

    @pytest.fixture
    def mock_dependencies(self):
        """Setup mocked dependencies."""
        with patch('module.dependency') as mock:
            yield mock

    def test_happy_path(self, mock_dependencies):
        """Test successful flow."""
        # Setup
        mock_dependencies.return_value = "data"

        # Execute
        result = run_feature_x()

        # Verify
        assert result["status"] == "success"
```

## ⚙️ Test Configuration

### pytest.ini

Configuration file at project root:

```ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -v --tb=short --strict-markers -ra
markers =
    unit: Unit tests
    integration: Integration tests
    slow: Slow-running tests
```

### conftest.py

Shared fixtures for all tests:

```python
# tests/conftest.py
import pytest

@pytest.fixture
def mock_gcs_client():
    """Provide mocked GCS client for all tests."""
    # Setup mock
    yield mock
    # Teardown
```

## 📚 Best Practices

### DO ✅

- Write tests before fixing bugs (TDD for bug fixes)
- Mock external dependencies (APIs, databases, GCS)
- Use descriptive test names (`test_should_return_error_when_user_not_found`)
- Test error paths, not just happy paths
- Keep tests fast (<1s per test)
- Use fixtures for common setup

### DON'T ❌

- Test implementation details (test behavior, not internals)
- Use real credentials in tests
- Make tests depend on external services
- Duplicate test logic (use fixtures)
- Ignore flaky tests (fix or remove them)
- Commit without running tests

## 🎯 Coverage Goals

| Test Type | Target Coverage |
|-----------|----------------|
| Overall | ≥60% (enforced in CI) |
| Unit Tests | >75% |
| Integration Tests | >65% |
| System Tests | >60% |

### View Coverage by Component

```bash
pytest tests/ --cov=src/api-service --cov-report=term-missing
```

Output shows which lines are not covered:
```
src/agent/routing_agent.py    85%   12-15, 45-48
src/agent/weather_utils.py    92%   67-69
```

## 🔗 Related Documentation

- **[TESTING.md](../TESTING.md)** - Comprehensive testing documentation
- **[CI_CD_README.md](../CI_CD_README.md)** - CI/CD pipeline guide
- **[NEW_TESTS_SUMMARY.md](../NEW_TESTS_SUMMARY.md)** - Summary of newly added tests

## 🆘 Getting Help

If tests are failing:

1. **Check test output** - Error messages are usually clear
2. **Run with `-vv`** - Get more detailed output
3. **Check CI logs** - GitHub Actions has full logs
4. **Review TESTING.md** - Comprehensive documentation
5. **Ask the team** - Slack #testing channel

---

**Happy Testing! 🧪**
