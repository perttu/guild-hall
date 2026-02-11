"""Unit tests for email service preference checking."""

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.email_preferences import EmailPreferences
from app.db.models.user import User
from app.services.email import EmailService


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid4(),
        email="test@example.com",
        hashed_password="hashed_password_here",
        display_name="Test User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def email_service(db_session: AsyncSession) -> EmailService:
    """Create email service instance."""
    return EmailService(db_session)


@pytest.mark.asyncio
async def test_send_weekly_progress_skipped_when_disabled(
    email_service: EmailService,
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Test weekly progress email skipped when preference disabled."""
    # Create email preferences with weekly_progress_enabled=False
    email_prefs = EmailPreferences(
        user_id=test_user.id,
        weekly_progress_enabled=False,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Attempt to send weekly progress email
    result = await email_service.send_weekly_progress(test_user.id)

    # Verify email was NOT sent (skipped due to preference)
    assert result is False


@pytest.mark.asyncio
async def test_send_weekly_progress_sent_when_enabled(
    email_service: EmailService,
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Test weekly progress email sent when preference enabled."""
    # Create email preferences with weekly_progress_enabled=True
    email_prefs = EmailPreferences(
        user_id=test_user.id,
        weekly_progress_enabled=True,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Attempt to send weekly progress email
    result = await email_service.send_weekly_progress(test_user.id)

    # Verify email was sent
    assert result is True


@pytest.mark.asyncio
async def test_send_weekly_progress_skipped_when_no_preferences(
    email_service: EmailService,
    test_user: User,
) -> None:
    """Test weekly progress email skipped when no preferences."""
    # No email preferences created for user

    # Attempt to send weekly progress email
    result = await email_service.send_weekly_progress(test_user.id)

    # Verify email was NOT sent (no preferences = skip)
    assert result is False


@pytest.mark.asyncio
async def test_send_event_notification_skipped_when_disabled(
    email_service: EmailService,
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Test event notification email skipped when preference disabled."""
    # Create email preferences with per_event_enabled=False
    email_prefs = EmailPreferences(
        user_id=test_user.id,
        weekly_progress_enabled=True,
        per_event_enabled=False,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Attempt to send event notification
    result = await email_service.send_event_notification(
        test_user.id, "evidence_review"
    )

    # Verify email was NOT sent (skipped due to preference)
    assert result is False


@pytest.mark.asyncio
async def test_send_event_notification_sent_when_enabled(
    email_service: EmailService,
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Test event notification email sent when preference enabled."""
    # Create email preferences with per_event_enabled=True
    email_prefs = EmailPreferences(
        user_id=test_user.id,
        weekly_progress_enabled=True,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Attempt to send event notification
    result = await email_service.send_event_notification(
        test_user.id, "achievement_unlocked"
    )

    # Verify email was sent
    assert result is True


@pytest.mark.asyncio
async def test_send_event_notification_skipped_when_no_preferences(
    email_service: EmailService,
    test_user: User,
) -> None:
    """Test event notification email skipped when no preferences."""
    # No email preferences created for user

    # Attempt to send event notification
    result = await email_service.send_event_notification(test_user.id, "new_quest")

    # Verify email was NOT sent (no preferences = skip)
    assert result is False


@pytest.mark.asyncio
async def test_get_email_preferences_returns_none_when_not_found(
    email_service: EmailService,
    test_user: User,
) -> None:
    """Test _get_email_preferences returns None when not found."""
    # No email preferences created for user

    # Get preferences
    preferences = await email_service._get_email_preferences(test_user.id)

    # Verify None is returned
    assert preferences is None


@pytest.mark.asyncio
async def test_get_email_preferences_returns_preferences_when_found(
    email_service: EmailService,
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Test _get_email_preferences returns preferences when found."""
    # Create email preferences
    email_prefs = EmailPreferences(
        user_id=test_user.id,
        weekly_progress_enabled=False,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Get preferences
    preferences = await email_service._get_email_preferences(test_user.id)

    # Verify preferences are returned with correct values
    assert preferences is not None
    assert preferences.user_id == test_user.id
    assert preferences.weekly_progress_enabled is False
    assert preferences.per_event_enabled is True
