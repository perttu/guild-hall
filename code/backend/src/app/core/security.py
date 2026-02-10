"""Security utilities for JWT token generation/validation and password hashing."""

from datetime import UTC, datetime, timedelta
from typing import cast

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.exceptions import InvalidTokenError

# Password hashing context using bcrypt
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_access_token(user_id: str, expires_delta: timedelta | None = None) -> str:
    """
    Create a JWT access token.

    Args:
        user_id: User identifier to encode in token
        expires_delta: Optional custom expiration time.
            Defaults to settings.ACCESS_TOKEN_EXPIRE_MINUTES

    Returns:
        JWT token string

    Example:
        >>> token = create_access_token(user_id="123e4567-e89b-12d3-a456-426614174000")
        >>> # Returns: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)

    expire = datetime.now(UTC) + expires_delta
    payload = {
        "sub": user_id,
        "exp": expire,
    }

    encoded_jwt = jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    return cast(str, encoded_jwt)


def create_refresh_token(user_id: str) -> str:
    """
    Create a JWT refresh token with 30-day expiration.

    Args:
        user_id: User identifier to encode in token

    Returns:
        JWT refresh token string

    Example:
        >>> token = create_refresh_token(user_id="123e4567-e89b-12d3-a456-426614174000")
        >>> # Returns: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
    """
    expires_delta = timedelta(days=settings.refresh_token_expire_days)
    expire = datetime.now(UTC) + expires_delta
    payload = {
        "sub": user_id,
        "exp": expire,
    }

    encoded_jwt = jwt.encode(
        payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )
    return cast(str, encoded_jwt)


def verify_token(token: str) -> str:
    """
    Verify a JWT token and extract the user_id.

    Args:
        token: JWT token string to verify

    Returns:
        User ID extracted from token's "sub" claim

    Raises:
        InvalidTokenError: If token is expired, malformed, or has invalid signature

    Example:
        >>> token = create_access_token(user_id="test-user")
        >>> user_id = verify_token(token)
        >>> assert user_id == "test-user"
    """
    try:
        payload = jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise InvalidTokenError("Token missing 'sub' claim")
        return user_id
    except JWTError as e:
        # JWTError covers ExpiredSignatureError, JWTClaimsError, etc.
        raise InvalidTokenError(f"Invalid token: {str(e)}") from e


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.

    Args:
        password: Plain text password to hash

    Returns:
        Bcrypt hash string (starts with $2b$)

    Example:
        >>> hashed = hash_password("mypassword123")
        >>> assert hashed.startswith("$2b$")
        >>> # Each call produces different hash due to random salt
        >>> hash1 = hash_password("same")
        >>> hash2 = hash_password("same")
        >>> assert hash1 != hash2
    """
    return cast(str, pwd_context.hash(password))


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against a bcrypt hash.

    Args:
        plain_password: Plain text password to verify
        hashed_password: Bcrypt hash to compare against

    Returns:
        True if password matches hash, False otherwise

    Example:
        >>> hashed = hash_password("correct_password")
        >>> assert verify_password("correct_password", hashed) is True
        >>> assert verify_password("wrong_password", hashed) is False
    """
    return cast(bool, pwd_context.verify(plain_password, hashed_password))
