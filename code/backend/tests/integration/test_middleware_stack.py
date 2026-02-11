"""Integration tests for middleware stack (CORS, Rate Limiting, Correlation ID, Logging, Metrics)."""

import re
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    """Create test client with full middleware stack."""
    app = create_app()
    return TestClient(app)


# ============================================================================
# CORRELATION ID MIDDLEWARE TESTS
# ============================================================================


def test_correlation_id_header_present_in_response(client: TestClient) -> None:
    """
    Test: X-Correlation-ID header is added to response.

    Catches:
    - Correlation ID middleware not installed
    - Header not added to response
    - Empty or invalid correlation ID

    False-green risk: Header exists but is static/empty string
    """
    response = client.get("/health")

    assert response.status_code == 200
    assert "X-Correlation-ID" in response.headers

    # Verify it's a valid UUID format
    correlation_id = response.headers["X-Correlation-ID"]
    uuid_pattern = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    )
    assert uuid_pattern.match(correlation_id), f"Invalid UUID format: {correlation_id}"


def test_correlation_id_unique_per_request(client: TestClient) -> None:
    """
    Test: Each request gets a unique correlation ID.

    Catches:
    - Static correlation ID reused across requests
    - Correlation ID not regenerated

    False-green risk: UUID generated but same value returned
    """
    response1 = client.get("/health")
    response2 = client.get("/health")

    correlation_id1 = response1.headers["X-Correlation-ID"]
    correlation_id2 = response2.headers["X-Correlation-ID"]

    assert correlation_id1 != correlation_id2, (
        "Correlation IDs must be unique per request"
    )


# ============================================================================
# CORS MIDDLEWARE TESTS
# ============================================================================


def test_cors_headers_present_for_localhost_3001(client: TestClient) -> None:
    """
    Test: CORS headers present for allowed origin localhost:3001.

    Catches:
    - CORS middleware not configured
    - Origin not in allow list
    - Credentials not allowed

    False-green risk: Headers present but origin validation not enforced
    """
    response = client.get(
        "/health",
        headers={"Origin": "http://localhost:3001"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers
    assert response.headers["access-control-allow-origin"] == "http://localhost:3001"
    assert "access-control-allow-credentials" in response.headers
    assert response.headers["access-control-allow-credentials"] == "true"


def test_cors_preflight_options_request(client: TestClient) -> None:
    """
    Test: CORS preflight OPTIONS request handled correctly.

    Catches:
    - Preflight requests blocked
    - CORS headers missing on OPTIONS
    - Allow-Methods not configured

    False-green risk: OPTIONS returns 200 but missing required headers
    """
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers
    assert "access-control-allow-methods" in response.headers


# ============================================================================
# METRICS MIDDLEWARE TESTS
# ============================================================================


def test_metrics_endpoint_accessible(client: TestClient) -> None:
    """
    Test: /metrics endpoint returns Prometheus metrics.

    Catches:
    - /metrics endpoint not registered
    - Metrics middleware not tracking requests
    - Wrong content type

    False-green risk: Endpoint exists but returns empty/static metrics
    """
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]

    # Verify Prometheus metrics format (contains metric definitions)
    content = response.text
    assert "http_requests_total" in content
    assert "http_request_duration_seconds" in content


def test_metrics_track_request_count(client: TestClient) -> None:
    """
    Test: Metrics middleware tracks request count.

    Catches:
    - Metrics not incremented on requests
    - Counter not registered
    - Labels not applied correctly

    False-green risk: Metrics exist but not incremented, showing stale data
    """
    # Make a request to /health
    client.get("/health")

    # Check metrics endpoint
    response = client.get("/metrics")
    content = response.text

    # Verify request was counted (metrics contain http_requests_total with /health endpoint)
    assert 'endpoint="/health"' in content
    assert 'method="GET"' in content
    assert 'status_code="200"' in content


def test_metrics_track_latency(client: TestClient) -> None:
    """
    Test: Metrics middleware tracks request latency.

    Catches:
    - Latency not recorded
    - Histogram not configured
    - Buckets not set

    False-green risk: Histogram exists but not observing values
    """
    # Make a request
    client.get("/health")

    # Check metrics
    response = client.get("/metrics")
    content = response.text

    # Verify latency histogram exists and has observations
    assert "http_request_duration_seconds" in content
    assert "_count" in content  # Histogram count
    assert "_sum" in content  # Histogram sum
    assert "_bucket" in content  # Histogram buckets


# ============================================================================
# RATE LIMITING MIDDLEWARE TESTS
# ============================================================================


@pytest.mark.asyncio
async def test_rate_limit_allows_requests_under_limit() -> None:
    """
    Test: Rate limiting allows requests under the limit.

    Catches:
    - Rate limiting rejecting valid requests
    - Limit configured too low

    False-green risk: All requests allowed because Redis connection failed (fail-open)
    """
    # Mock Redis to simulate rate limiting
    with patch("app.core.rate_limit.aioredis.from_url") as mock_redis:
        mock_client = AsyncMock()
        mock_client.ping = AsyncMock()
        mock_client.incr = AsyncMock(side_effect=[1, 2, 3, 4, 5])  # Under limit
        mock_client.expire = AsyncMock()
        mock_redis.return_value = mock_client

        app = create_app()
        client = TestClient(app)

        # Make 5 requests (under default limit of 100)
        for i in range(5):
            response = client.get("/health")
            assert response.status_code == 200, f"Request {i + 1} should succeed"


def test_rate_limit_blocks_requests_over_limit() -> None:
    """
    Test: Rate limiting blocks requests exceeding the limit.

    Catches:
    - Rate limiting not enforcing limits
    - 429 status not returned
    - Retry-After header missing

    False-green risk: Returns 429 but continues processing request
    """
    with patch("app.core.rate_limit.aioredis") as mock_aioredis:
        # Create a proper async mock Redis client
        mock_client = AsyncMock()
        mock_client.incr = AsyncMock(return_value=101)  # Over default limit
        mock_client.ttl = AsyncMock(return_value=30)  # 30 seconds remaining

        # Make from_url return the mock client
        async def mock_from_url(*args, **kwargs):
            return mock_client

        mock_aioredis.from_url = mock_from_url

        app = create_app()
        client = TestClient(app)

        # Request should be rate limited
        response = client.get("/health")

        assert response.status_code == 429
        assert "Retry-After" in response.headers
        assert int(response.headers["Retry-After"]) > 0


def test_rate_limit_auth_endpoints_lower_limit() -> None:
    """
    Test: Rate limit configuration varies by path (/auth/* vs default).

    Catches:
    - All endpoints using same rate limit
    - Path-based rate limiting not implemented

    False-green risk: Middleware exists but ignores path

    Note: This test verifies the configuration logic, not enforcement.
    Actual enforcement is tested in test_rate_limit_blocks_requests_over_limit.
    """
    from app.core.config import settings

    # Verify auth endpoints have lower limit configured
    assert settings.rate_limit_auth == 5
    assert settings.rate_limit_default == 100
    assert settings.rate_limit_auth < settings.rate_limit_default


@pytest.mark.asyncio
async def test_rate_limit_fails_open_when_redis_unavailable() -> None:
    """
    Test: Rate limiting fails open (allows requests) when Redis unavailable.

    Catches:
    - Service broken when Redis down
    - Fail-closed behavior (rejecting all requests)

    False-green risk: Requests succeed but Redis silently failing
    """
    with patch("app.core.rate_limit.aioredis.from_url") as mock_redis:
        # Simulate Redis connection failure
        mock_redis.side_effect = Exception("Redis connection failed")

        app = create_app()
        client = TestClient(app)

        # Request should succeed despite Redis failure (fail-open)
        response = client.get("/health")
        assert response.status_code == 200


# ============================================================================
# STRUCTURED LOGGING MIDDLEWARE TESTS
# ============================================================================


@patch("app.core.logging_middleware.logger")
def test_logging_middleware_logs_requests(
    mock_logger: AsyncMock, client: TestClient
) -> None:
    """
    Test: Structured logging middleware logs each request.

    Catches:
    - Logging middleware not installed
    - Requests not logged
    - Missing structured fields

    False-green risk: Logs written but missing key fields (correlation_id, latency)
    """
    response = client.get("/health")
    assert response.status_code == 200

    # Verify logger.info was called
    mock_logger.info.assert_called()

    # Get the logged call
    call_args = mock_logger.info.call_args

    # Verify required fields present
    assert call_args[0][0] == "request_completed"
    assert "correlation_id" in call_args[1]
    assert "method" in call_args[1]
    assert "path" in call_args[1]
    assert "status_code" in call_args[1]
    assert "latency_ms" in call_args[1]

    # Verify values
    assert call_args[1]["method"] == "GET"
    assert call_args[1]["path"] == "/health"
    assert call_args[1]["status_code"] == 200
    assert isinstance(call_args[1]["latency_ms"], (int, float))
    assert call_args[1]["latency_ms"] >= 0


@patch("app.core.logging_middleware.logger")
def test_logging_includes_correlation_id(
    mock_logger: AsyncMock, client: TestClient
) -> None:
    """
    Test: Logged correlation_id matches response header.

    Catches:
    - Correlation ID not propagated to logs
    - Logging running before correlation middleware

    False-green risk: Logs contain 'unknown' or static correlation_id
    """
    response = client.get("/health")

    # Get correlation ID from response header
    correlation_id_header = response.headers["X-Correlation-ID"]

    # Verify it's in the logs
    call_args = mock_logger.info.call_args
    assert call_args[1]["correlation_id"] == correlation_id_header


# ============================================================================
# MIDDLEWARE ORDERING TESTS
# ============================================================================


def test_middleware_order_correlation_before_logging(client: TestClient) -> None:
    """
    Test: Correlation ID middleware runs before logging middleware.

    Catches:
    - Wrong middleware order
    - Logs missing correlation ID

    False-green risk: Both middleware present but wrong order
    """
    with patch("app.core.logging_middleware.logger") as mock_logger:
        response = client.get("/health")

        # Verify correlation ID exists in response
        assert "X-Correlation-ID" in response.headers

        # Verify correlation ID exists in logs (not 'unknown')
        call_args = mock_logger.info.call_args
        correlation_id = call_args[1]["correlation_id"]
        assert correlation_id != "unknown"
        assert len(correlation_id) > 0


def test_middleware_order_cors_before_auth(client: TestClient) -> None:
    """
    Test: CORS middleware runs before Auth middleware.

    Catches:
    - Wrong middleware order
    - Preflight blocked by auth

    False-green risk: OPTIONS allowed but other CORS headers missing
    """
    # Preflight request should succeed without auth token
    response = client.options(
        "/api/v1/user/profile",  # Protected endpoint
        headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": "GET",
        },
    )

    # Should not get 401 (auth should not run on OPTIONS)
    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers


# ============================================================================
# END-TO-END INTEGRATION TESTS
# ============================================================================


def test_complete_middleware_stack_integration(client: TestClient) -> None:
    """
    Test: Full middleware stack working together.

    Catches:
    - Middleware conflicts
    - Missing middleware
    - Ordering issues

    Verifies:
    1. Correlation ID generated
    2. CORS headers present
    3. Metrics tracked
    4. Request logged
    5. Response successful
    """
    with patch("app.core.logging_middleware.logger") as mock_logger:
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:3001"},
        )

        # 1. Response successful
        assert response.status_code == 200

        # 2. Correlation ID present
        assert "X-Correlation-ID" in response.headers

        # 3. CORS headers present
        assert "access-control-allow-origin" in response.headers

        # 4. Metrics tracked (verify by hitting /metrics)
        metrics_response = client.get("/metrics")
        assert "http_requests_total" in metrics_response.text

        # 5. Request logged
        mock_logger.info.assert_called()
