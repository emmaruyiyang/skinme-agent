# CI/CD Pipeline Documentation

## Overview

This repository uses GitHub Actions for continuous integration and testing. The pipeline automatically runs on every push and pull request to ensure code quality and test coverage.

## Pipeline Features

### ✅ What the Pipeline Does

1. **Builds Docker Images** - Containerized build for consistency
2. **Code Quality Checks** - Black formatter and Flake8 linter
3. **Unit Tests** - Fast, isolated component tests
4. **Integration Tests** - Tests component interactions
5. **System Tests** - End-to-end API testing
6. **Coverage Analysis** - Enforces 60% minimum coverage
7. **Frontend Validation** - TypeScript checking and build verification
8. **Automated Reporting** - Test summaries and Slack notifications

### ❌ What the Pipeline Does NOT Do

- **No Automatic Deployment** - Deployment is handled separately by the deployment team
- The pipeline focuses solely on testing and quality assurance

## Pipeline Workflow

```
┌─────────────────┐
│   Push/PR to    │
│  main/milestone │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Build Docker   │
│     Image       │
└────────┬────────┘
         │
         ├────────────────────┬─────────────────┬────────────────┐
         ▼                    ▼                 ▼                ▼
┌────────────────┐  ┌──────────────┐  ┌─────────────┐  ┌──────────────┐
│ Code Quality   │  │  Unit Tests  │  │ Integration │  │  System Tests│
│  (Lint/Format) │  │  + Coverage  │  │   Tests     │  │     (E2E)    │
└────────┬───────┘  └──────┬───────┘  └──────┬──────┘  └──────┬───────┘
         │                 │                  │                 │
         └─────────────────┴──────────────────┴─────────────────┘
                                    │
                                    ▼
                          ┌──────────────────┐
                          │  Combined        │
                          │  Coverage Report │
                          │  (60% threshold) │
                          └─────────┬────────┘
                                    │
                          ┌─────────▼─────────┐
                          │  Frontend Tests   │
                          │  (TypeScript +    │
                          │   Build)          │
                          └─────────┬─────────┘
                                    │
                          ┌─────────▼─────────┐
                          │  Test Summary &   │
                          │  Notifications    │
                          └───────────────────┘
```

## Configuration

### Environment Variables

The pipeline uses these environment variables (defined in `.github/workflows/ci.yml`):

```yaml
IMAGE_NAME: skincare-api
COVERAGE_THRESHOLD: 60
```

### Branch Triggers

Pipeline runs on:
- `main`
- `milestone3`
- `milestone4`
- `milestone5`

## Test Coverage Requirements

**Minimum Coverage:** 60%

The pipeline will **fail** if test coverage drops below 60%. Coverage is calculated across:
- Unit tests
- Integration tests

See [TESTING.md](./TESTING.md) for detailed coverage information.

## Running Tests Locally

Before pushing, run tests locally to catch issues early:

```bash
# Backend tests
docker-compose run skincare-api pytest tests/ --cov=src/api-service --cov-report=term

# Frontend checks
cd src/frontend
npm run lint
npm run type-check
npm run build
```

## Pipeline Jobs

### 1. Build (Docker Image)

**Purpose:** Creates a consistent build environment

```bash
docker build -t skincare-api:$GITHUB_SHA -f src/api-service/Dockerfile src/api-service/
```

**Artifacts:** Docker image saved and shared across jobs

---

### 2. Code Quality Checks

**Purpose:** Enforces code formatting and linting standards

**Tools:**
- **Black:** Python code formatter (line length: 120)
- **Flake8:** Python linter

**Failure Conditions:**
- Black formatting violations (hard fail)
- Flake8 warnings (soft fail - informational)

---

### 3. Unit Tests

**Purpose:** Tests individual components in isolation

**Coverage:**
- `tests/unit/test_personalization_cache.py`
- `tests/unit/test_personalization_context_retriever.py`
- `tests/unit/test_personalization_profile_manager.py`
- `tests/unit/test_utils.py`

**Artifacts:**
- `coverage-unit.xml` (coverage report)
- `coverage-unit-html/` (HTML coverage report)

---

### 4. Integration Tests

**Purpose:** Tests how components work together

**Coverage:**
- `tests/integration/test_api.py`

**Artifacts:**
- `coverage-integration.xml`
- `coverage-integration-html/`

---

### 5. System Tests (E2E)

**Purpose:** Tests the entire system end-to-end

**Process:**
1. Starts API server in Docker container
2. Waits for health check to pass
3. Runs system tests against live server
4. Collects logs

**Coverage:**
- `tests/system/test_system_api.py`

---

### 6. Coverage Report

**Purpose:** Combines coverage from all tests and enforces threshold

**Threshold:** 60% minimum

**Output:**
- Combined coverage XML
- HTML report (downloadable artifact)
- PR comment with coverage badge (if configured)

**Failure Conditions:**
- Coverage below 60%

---

### 7. Frontend Tests

**Purpose:** Validates TypeScript types and build process

**Checks:**
- ESLint (code quality)
- TypeScript type checking (`tsc --noEmit`)
- Production build (`npm run build`)

---

### 8. Test Summary

**Purpose:** Aggregates all results and sends notifications

**Features:**
- ✅/❌ Status for each test type
- Coverage percentage display
- GitHub Actions summary page
- Slack notifications (optional)

## Viewing Results

### GitHub Actions UI

1. Go to the "Actions" tab in GitHub
2. Click on the latest workflow run
3. View each job's logs and results

### Coverage Reports

Download coverage artifacts:

1. Go to workflow run
2. Scroll to "Artifacts" section
3. Download `coverage-combined`
4. Open `index.html` in browser

### GitHub Summary

Each run creates a summary with:
- Test results table
- Coverage metrics
- Next steps

## Slack Notifications (Optional)

To enable Slack notifications:

1. Create a Slack webhook URL
2. Add to GitHub Secrets as `SLACK_WEBHOOK_URL`
3. Pipeline will automatically send notifications

Notification includes:
- ✅/❌ Pipeline status
- Coverage percentage
- Link to commit and workflow run
- Individual test results

## Troubleshooting

### Pipeline Fails on Coverage

**Problem:** Coverage below 60%

**Solution:**
1. Download coverage HTML report
2. Identify untested code (highlighted in red)
3. Add tests for uncovered lines
4. See [TESTING.md](./TESTING.md) for gaps

### Docker Build Fails

**Problem:** Docker image won't build

**Solution:**
1. Check Dockerfile syntax
2. Test build locally: `docker build -f src/api-service/Dockerfile src/api-service/`
3. Review build logs in Actions

### System Tests Timeout

**Problem:** Server doesn't start in time

**Solution:**
1. Check server logs in workflow output
2. Verify health endpoint works locally
3. Increase timeout if needed (currently 30 attempts × 2s = 60s)

### Flake8 Warnings

**Problem:** Linting warnings appear

**Solution:**
- Flake8 is set to `continue-on-error: true`
- Warnings won't fail the build but should be addressed
- Run `flake8 src/api-service/` locally to fix

## Modifying the Pipeline

### Adding New Tests

1. Add test file to appropriate directory:
   - `tests/unit/` - Unit tests
   - `tests/integration/` - Integration tests
   - `tests/system/` - System tests

2. Follow naming convention: `test_*.py`

3. Tests will automatically run in next pipeline

### Changing Coverage Threshold

Edit `.github/workflows/ci.yml`:

```yaml
env:
  COVERAGE_THRESHOLD: 70  # Change from 60 to 70
```

### Adding New Pipeline Stages

Edit `.github/workflows/ci.yml` and add a new job:

```yaml
my-new-job:
  name: My New Job
  runs-on: ubuntu-latest
  needs: build  # Dependencies
  steps:
    - name: Checkout
      uses: actions/checkout@v4
    # Add your steps here
```

## Best Practices

### Before Committing

✅ **DO:**
- Run tests locally
- Check code formatting with Black
- Ensure coverage is acceptable
- Write meaningful commit messages

❌ **DON'T:**
- Commit untested code
- Skip linting errors
- Lower coverage threshold to pass tests
- Push directly to main without PR

### Pull Requests

- Create PR for all changes
- Wait for green checkmark before merging
- Address any test failures immediately
- Review coverage report before approval

## FAQ

**Q: Why doesn't the pipeline deploy automatically?**
A: Deployment is handled separately by the deployment team to maintain control over production releases.

**Q: Can I skip tests for a specific commit?**
A: No, all commits must pass tests. This ensures code quality.

**Q: What if an external service is down during tests?**
A: Tests should mock external services. See [TESTING.md](./TESTING.md) for details.

**Q: How long does the pipeline take?**
A: Typically 10-15 minutes for full pipeline.

**Q: Can I run only specific tests in CI?**
A: Not currently. All tests run on every push. Run specific tests locally instead.

## Related Documentation

- [TESTING.md](./TESTING.md) - Detailed testing documentation
- [pytest.ini](./pytest.ini) - Pytest configuration
- [.github/workflows/ci.yml](./.github/workflows/ci.yml) - Pipeline configuration

## Support

For questions or issues with the CI/CD pipeline:
1. Check this documentation
2. Review failed workflow logs
3. Ask in team Slack channel

---

**Pipeline Version:** 2.0
**Last Updated:** 2025-12-10
**Maintained By:** Development Team
