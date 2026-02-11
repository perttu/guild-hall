"""Authentication endpoints for user registration, login, and token refresh."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
    verify_token,
)
from app.db.models import User
from app.db.models.email_preferences import EmailPreferences
from app.db.models.privacy_settings import PrivacySettings
from app.schemas.auth import (
    AuthLogin,
    AuthRefreshRequest,
    AuthRegister,
    AuthToken,
    UserResponse,
)

router = APIRouter()


@router.post(
    "/register",
    response_model=AuthToken,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    responses={
        201: {"description": "User successfully registered"},
        400: {"description": "Email already registered"},
        422: {
            "description": (
                "Validation error (invalid email format or password too short)"
            )
        },
    },
)
async def register(
    user_data: AuthRegister,
    db: AsyncSession = Depends(get_db),
) -> AuthToken:
    """
    Register a new user account.

    Validates:
    - Email format (via EmailStr type)
    - Password minimum 8 characters
    - Email uniqueness (database constraint)

    Returns:
    - 201 Created with access_token, refresh_token, and user object
    - 400 Bad Request if email already exists
    - 422 Unprocessable Entity for validation errors
    """
    # Check if email already exists
    result = await db.execute(select(User).where(User.email == user_data.email))
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create new user with hashed password
    hashed_password = hash_password(user_data.password)

    new_user = User(
        email=user_data.email,
        hashed_password=hashed_password,
        display_name=user_data.display_name,
        role="user",  # Default role
        points=0,  # Default points
    )

    try:
        db.add(new_user)
        await db.flush()  # Get the user ID before commit
        await db.refresh(new_user)

        # Create default privacy settings for the new user
        privacy_settings = PrivacySettings(
            user_id=new_user.id,
            profile_public=True,
            show_on_leaderboard=True,
        )
        db.add(privacy_settings)

        # Create default email preferences for the new user
        email_preferences = EmailPreferences(
            user_id=new_user.id,
            weekly_progress_enabled=True,
            per_event_enabled=True,
        )
        db.add(email_preferences)

        # Generate tokens
        access_token = create_access_token(user_id=str(new_user.id))
        refresh_token = create_refresh_token(user_id=str(new_user.id))

        # Commit the transaction
        await db.commit()

        # Return token response
        return AuthToken(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            user=UserResponse.model_validate(new_user),
        )

    except IntegrityError as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        ) from e


@router.post(
    "/login",
    response_model=AuthToken,
    summary="Login with email and password",
    responses={
        200: {"description": "Successfully authenticated"},
        401: {"description": "Invalid credentials"},
        422: {"description": "Validation error"},
    },
)
async def login(
    credentials: AuthLogin,
    db: AsyncSession = Depends(get_db),
) -> AuthToken:
    """
    Authenticate user with email and password.

    Validates:
    - Email exists in database
    - Password matches hashed password

    Returns:
    - 200 OK with access_token, refresh_token, and user object
    - 401 Unauthorized if credentials invalid
    """
    # Find user by email
    result = await db.execute(select(User).where(User.email == credentials.email))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Verify password
    if not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Generate tokens
    access_token = create_access_token(user_id=str(user.id))
    refresh_token = create_refresh_token(user_id=str(user.id))

    # Return token response
    return AuthToken(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=dict[str, str],
    summary="Refresh access token",
    responses={
        200: {"description": "New access token generated"},
        401: {"description": "Invalid or expired refresh token"},
    },
)
async def refresh(
    token_data: AuthRefreshRequest,
) -> dict[str, str]:
    """
    Generate new access token using refresh token.

    Validates:
    - Refresh token is valid and not expired

    Returns:
    - 200 OK with new access_token
    - 401 Unauthorized if refresh token invalid/expired
    """
    try:
        # Verify refresh token and extract user_id
        user_id = verify_token(token_data.refresh_token)

        # Generate new access token
        access_token = create_access_token(user_id=user_id)

        return {
            "access_token": access_token,
            "token_type": "bearer",
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired refresh token: {str(e)}",
        ) from e
