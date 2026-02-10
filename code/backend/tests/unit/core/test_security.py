"""Unit tests for core.security module (JWT and password utilities)."""

import time
from datetime import timedelta

import pytest
from jose import jwt

from app.core.config import settings
from app.core.exceptions import InvalidTokenError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)


class TestCreateAccessToken:
    """Tests for create_access_token function."""

    def test_creates_valid_jwt_string(self) -> None:
        """Token should be a valid JWT string that can be decoded."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        token = create_access_token(user_id=user_id)

        # Should be a non-empty string
        assert isinstance(token, str)
        assert len(token) > 0

        # Should be decodable as JWT
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload is not None

    def test_token_contains_correct_user_id(self) -> None:
        """Token payload should contain user_id in 'sub' claim."""
        user_id = "test-user-123"
        token = create_access_token(user_id=user_id)

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload.get("sub") == user_id

    def test_token_has_expiration_claim(self) -> None:
        """Token should have 'exp' claim set to future timestamp."""
        user_id = "test-user"
        token = create_access_token(user_id=user_id)

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert "exp" in payload
        # Expiration should be in the future
        assert payload["exp"] > time.time()

    def test_default_expiration_is_30_minutes(self) -> None:
        """Token should expire in 30 minutes by default."""
        user_id = "test-user"
        before_time = time.time()
        token = create_access_token(user_id=user_id)
        after_time = time.time()

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        exp_time = payload["exp"]

        # Expiration should be ~30 minutes from now (with small tolerance)
        expected_exp = before_time + (30 * 60)
        tolerance = 5  # 5 seconds tolerance
        assert abs(exp_time - expected_exp) < tolerance

    def test_custom_expiration_delta(self) -> None:
        """Token should respect custom expires_delta parameter."""
        user_id = "test-user"
        custom_delta = timedelta(minutes=5)
        before_time = time.time()
        token = create_access_token(user_id=user_id, expires_delta=custom_delta)

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        exp_time = payload["exp"]

        # Expiration should be ~5 minutes from now
        expected_exp = before_time + (5 * 60)
        tolerance = 5
        assert abs(exp_time - expected_exp) < tolerance


class TestCreateRefreshToken:
    """Tests for create_refresh_token function."""

    def test_creates_valid_jwt_string(self) -> None:
        """Refresh token should be a valid JWT string."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        token = create_refresh_token(user_id=user_id)

        assert isinstance(token, str)
        assert len(token) > 0

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload is not None

    def test_token_contains_correct_user_id(self) -> None:
        """Refresh token should contain user_id in 'sub' claim."""
        user_id = "refresh-test-user"
        token = create_refresh_token(user_id=user_id)

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        assert payload.get("sub") == user_id

    def test_expiration_is_30_days(self) -> None:
        """Refresh token should expire in 30 days."""
        user_id = "test-user"
        before_time = time.time()
        token = create_refresh_token(user_id=user_id)

        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        exp_time = payload["exp"]

        # Expiration should be ~30 days from now
        expected_exp = before_time + (30 * 24 * 60 * 60)
        tolerance = 5
        assert abs(exp_time - expected_exp) < tolerance


class TestVerifyToken:
    """Tests for verify_token function."""

    def test_extracts_user_id_from_valid_token(self) -> None:
        """Should extract user_id from valid token."""
        user_id = "valid-user-123"
        token = create_access_token(user_id=user_id)

        extracted_user_id = verify_token(token)
        assert extracted_user_id == user_id

    def test_raises_error_on_expired_token(self) -> None:
        """Should raise InvalidTokenError for expired token."""
        user_id = "test-user"
        # Create token that expires immediately (negative delta means already expired)
        expired_token = create_access_token(
            user_id=user_id, expires_delta=timedelta(seconds=-1)
        )

        # Give it a moment to ensure expiration
        time.sleep(0.1)

        with pytest.raises(InvalidTokenError) as exc_info:
            verify_token(expired_token)
        assert "Invalid token" in str(exc_info.value)

    def test_raises_error_on_malformed_token(self) -> None:
        """Should raise InvalidTokenError for malformed token."""
        malformed_tokens = [
            "not-a-jwt-token",
            "header.payload",  # Missing signature
            "a.b.c.d",  # Too many parts
            "",  # Empty string
        ]

        for malformed in malformed_tokens:
            with pytest.raises(InvalidTokenError):
                verify_token(malformed)

    def test_raises_error_on_tampered_token(self) -> None:
        """Should raise InvalidTokenError when token signature is invalid."""
        user_id = "test-user"
        token = create_access_token(user_id=user_id)

        # Tamper with token by replacing signature with invalid value
        parts = token.split(".")
        # Use a completely different signature that will definitely fail verification
        tampered_token = f"{parts[0]}.{parts[1]}.invalid_signature_xyz123"

        with pytest.raises(InvalidTokenError):
            verify_token(tampered_token)

    def test_raises_error_on_token_without_sub_claim(self) -> None:
        """Should raise InvalidTokenError if token missing 'sub' claim."""
        # Manually create token without 'sub' claim
        payload = {"exp": time.time() + 3600}  # No 'sub' claim
        token = jwt.encode(
            payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
        )

        with pytest.raises(InvalidTokenError) as exc_info:
            verify_token(token)
        assert "missing 'sub' claim" in str(exc_info.value).lower()


class TestHashPassword:
    """Tests for hash_password function."""

    def test_produces_bcrypt_hash(self) -> None:
        """Should produce bcrypt hash starting with $2b$."""
        password = "mypassword123"
        hashed = hash_password(password)

        assert isinstance(hashed, str)
        assert hashed.startswith("$2b$")

    def test_same_password_produces_different_hashes(self) -> None:
        """Same password hashed twice should produce different hashes (salt randomization)."""
        password = "same-password"
        hash1 = hash_password(password)
        hash2 = hash_password(password)

        # Hashes should be different due to random salt
        assert hash1 != hash2
        # But both should start with bcrypt identifier
        assert hash1.startswith("$2b$")
        assert hash2.startswith("$2b$")

    def test_hash_length_is_reasonable(self) -> None:
        """Bcrypt hash should have expected length."""
        password = "test"
        hashed = hash_password(password)

        # Bcrypt hashes are typically 60 characters
        assert len(hashed) == 60


class TestVerifyPassword:
    """Tests for verify_password function."""

    def test_returns_true_for_correct_password(self) -> None:
        """Should return True when password matches hash."""
        password = "correct_password"
        hashed = hash_password(password)

        result = verify_password(password, hashed)
        assert result is True

    def test_returns_false_for_wrong_password(self) -> None:
        """Should return False when password doesn't match hash."""
        correct_password = "correct_password"
        wrong_password = "wrong_password"
        hashed = hash_password(correct_password)

        result = verify_password(wrong_password, hashed)
        assert result is False

    def test_case_sensitive_verification(self) -> None:
        """Password verification should be case-sensitive."""
        password = "CaseSensitive"
        hashed = hash_password(password)

        assert verify_password("CaseSensitive", hashed) is True
        assert verify_password("casesensitive", hashed) is False
        assert verify_password("CASESENSITIVE", hashed) is False

    def test_works_with_special_characters(self) -> None:
        """Should handle passwords with special characters."""
        password = "P@ssw0rd!#$%^&*()"
        hashed = hash_password(password)

        assert verify_password(password, hashed) is True
        assert verify_password("P@ssw0rd", hashed) is False


class TestPasswordAndTokenIntegration:
    """Integration tests for password and token utilities."""

    def test_full_authentication_flow(self) -> None:
        """Test complete auth flow: hash password, create token, verify token."""
        # Step 1: Hash a password
        password = "user_password_123"
        hashed_password = hash_password(password)

        # Step 2: Verify password (simulating login)
        assert verify_password(password, hashed_password) is True

        # Step 3: Create access token after successful password verification
        user_id = "authenticated-user-id"
        access_token = create_access_token(user_id=user_id)

        # Step 4: Verify token
        extracted_user_id = verify_token(access_token)
        assert extracted_user_id == user_id

    def test_refresh_token_flow(self) -> None:
        """Test refresh token creation and verification."""
        user_id = "refresh-user-id"

        # Create refresh token
        refresh_token = create_refresh_token(user_id=user_id)

        # Verify refresh token
        extracted_user_id = verify_token(refresh_token)
        assert extracted_user_id == user_id
