"""Integration tests for auth middleware and JWT verification."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app

client = TestClient(app)


class TestAuthMiddleware:
    """Test suite for AuthMiddleware JWT validation."""

    def test_public_route_health_no_auth_required(self):
        """
        Test: Health check endpoint accessible without authentication.

        What failure would this test catch?
        - Middleware incorrectly requiring auth on public routes
        - Health check blocked by 401 preventing monitoring

        What change would make this test pass incorrectly?
        - Hardcoding /health as special case but missing other public routes
        """
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_public_route_docs_no_auth_required(self):
        """
        Test: OpenAPI docs accessible without authentication.

        What failure would this test catch?
        - Middleware blocking /docs endpoint
        - Developers unable to view API documentation
        """
        response = client.get("/docs")
        # 200 or 404 (404 if debug=False disables docs)
        assert response.status_code in [200, 404]

    def test_protected_route_without_token_returns_401(self):
        """
        Test: Protected endpoint rejects requests without Authorization header.

        What failure would this test catch?
        - Middleware allowing unauthorized access to protected routes
        - Missing token validation logic

        What change would make this test pass incorrectly?
        - Returning 401 for all routes (breaking public routes)
        - Hardcoding 401 response without actually checking for token
        """
        response = client.get("/api/v1/user/profile")
        assert response.status_code == 401
        assert "detail" in response.json()
        assert "authorization" in response.json()["detail"].lower()

    def test_protected_route_with_invalid_token_format_returns_401(self):
        """
        Test: Malformed Authorization header rejected.

        What failure would this test catch?
        - Middleware accepting non-Bearer tokens
        - Middleware crashing on malformed headers instead of returning 401

        What change would make this test pass incorrectly?
        - Only checking for "Bearer" keyword without validating token
        """
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": "Token xyz123"}
        )
        assert response.status_code == 401
        assert "detail" in response.json()
        assert "bearer" in response.json()["detail"].lower()

    def test_protected_route_with_malformed_token_returns_401(self):
        """
        Test: Invalid JWT token rejected.

        What failure would this test catch?
        - verify_token() not called or exceptions not caught
        - Middleware crashing instead of returning error response

        What change would make this test pass incorrectly?
        - Catching all exceptions and returning 401 without validating token structure
        """
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": "Bearer not-a-valid-jwt"}
        )
        assert response.status_code == 401
        assert "detail" in response.json()
        assert "invalid" in response.json()["detail"].lower()

    def test_protected_route_with_expired_token_returns_401(self):
        """
        Test: Expired JWT token rejected.

        What failure would this test catch?
        - verify_token() not checking expiration timestamp
        - Middleware accepting expired tokens

        What change would make this test pass incorrectly?
        - Only checking token signature without validating exp claim
        """
        # Create token that expired 1 hour ago
        expired_token = create_access_token(
            user_id="test-user", expires_delta=timedelta(hours=-1)
        )
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {expired_token}"}
        )
        assert response.status_code == 401
        assert "detail" in response.json()

    def test_protected_route_with_valid_token_returns_200(self):
        """
        Test: Valid JWT token grants access to protected endpoint.

        What failure would this test catch?
        - Middleware rejecting valid tokens
        - request.state.user_id not set, causing endpoint to fail

        What change would make this test pass incorrectly?
        - Middleware allowing all requests through without validation
        - Endpoint returning 200 without checking user_id
        """
        valid_token = create_access_token(user_id="test-user-123")
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {valid_token}"}
        )
        assert response.status_code == 200
        assert response.json()["user_id"] == "test-user-123"

    def test_middleware_attaches_user_id_to_request_state(self):
        """
        Test: Middleware sets request.state.user_id for endpoint access.

        What failure would this test catch?
        - Middleware validating token but forgetting to set request.state.user_id
        - get_current_user dependency not finding user_id

        What change would make this test pass incorrectly?
        - Endpoint returning hardcoded user_id instead of from request.state
        """
        test_user_id = "user-uuid-456"
        valid_token = create_access_token(user_id=test_user_id)
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {valid_token}"}
        )
        assert response.status_code == 200
        # Endpoint returns user_id from request.state
        assert response.json()["user_id"] == test_user_id

    def test_public_auth_routes_no_token_required(self):
        """
        Test: Auth endpoints (login, register) accessible without token.

        What failure would this test catch?
        - Middleware blocking /auth/* routes
        - Users unable to login/register (chicken-and-egg problem)

        What change would make this test pass incorrectly?
        - Exempting /auth but not /auth/login (incomplete pattern match)
        """
        # /auth routes don't exist yet, but middleware should allow them
        # Expect 404 (route not found) not 401 (unauthorized)
        response = client.get("/auth/login")
        assert response.status_code == 404  # Not 401

        response = client.post("/auth/register")
        assert response.status_code == 404  # Not 401


class TestGetCurrentUserDependency:
    """Test suite for get_current_user dependency function."""

    def test_dependency_returns_user_id_when_authenticated(self):
        """
        Test: Dependency extracts user_id from request.state.

        What failure would this test catch?
        - Dependency not reading from request.state
        - Dependency returning wrong value type

        What change would make this test pass incorrectly?
        - Hardcoding return value instead of reading from request
        """
        test_user_id = "dependency-test-user"
        valid_token = create_access_token(user_id=test_user_id)
        response = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {valid_token}"}
        )
        assert response.status_code == 200
        assert response.json()["user_id"] == test_user_id

    def test_multiple_requests_with_different_users(self):
        """
        Test: Dependency correctly isolates user_id per request.

        What failure would this test catch?
        - Global state sharing user_id between requests
        - Race conditions in concurrent request handling

        What change would make this test pass incorrectly?
        - Test running sequentially hiding concurrency bugs
        """
        user1_token = create_access_token(user_id="user-one")
        user2_token = create_access_token(user_id="user-two")

        response1 = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {user1_token}"}
        )
        response2 = client.get(
            "/api/v1/user/profile", headers={"Authorization": f"Bearer {user2_token}"}
        )

        assert response1.json()["user_id"] == "user-one"
        assert response2.json()["user_id"] == "user-two"
