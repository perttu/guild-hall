"""Notifications endpoints for listing user notifications."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.schemas.notification import NotificationListResponse, NotificationResponse
from app.services.notification import NotificationService

router = APIRouter()


@router.get(
    "",
    response_model=NotificationListResponse,
    summary="Get user's notifications",
    responses={
        200: {"description": "List of user's notifications with unread count"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def get_notifications(
    unread_only: bool = Query(
        False,
        description="If true, return only unread notifications (read_at IS NULL)",
    ),
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> NotificationListResponse:
    """
    Get authenticated user's notifications.

    Filters:
    - unread_only: Optional filter to return only unread notifications (read_at IS NULL)

    Sorting:
    - Results sorted by created_at descending (newest first)

    Authorization:
    - Requires authentication (JWT token)
    - Returns only the authenticated user's notifications

    Returns:
    - List of notification records with fields: id, type, message, reference_id, read_at, created_at
    - unread_count: Total count of unread notifications (always included regardless of filter)
    - Empty array if user has no notifications

    Security:
    - Only returns notifications for the authenticated user
    - User ID verified from JWT token via get_current_user dependency
    """
    service = NotificationService(db)
    notifications, unread_count = await service.list_notifications(user_id, unread_only)

    # Build response
    notification_items = [
        NotificationResponse.model_validate(notification)
        for notification in notifications
    ]

    return NotificationListResponse(
        notifications=notification_items,
        unread_count=unread_count,
    )
