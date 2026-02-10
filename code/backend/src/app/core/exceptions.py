"""Core application exceptions."""


class InvalidTokenError(Exception):
    """Raised when a JWT token is invalid, expired, or malformed."""

    pass
