"""Notifications endpoints for listing user notifications."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.schemas.notification import (
    MarkAllReadResponse,
    NotificationListResponse,
    NotificationResponse,
)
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
    - List of notification records with fields: id, type, message,
      reference_id, read_at, created_at
    - unread_count: Total count of unread notifications
      (always included regardless of filter)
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


@router.post(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    summary="Mark notification as read",
    responses={
        200: {"description": "Notification marked as read successfully"},
        401: {"description": "Unauthorized - authentication required"},
        403: {"description": "Forbidden - notification belongs to another user"},
        404: {"description": "Notification not found"},
    },
)
async def mark_notification_as_read(
    notification_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> NotificationResponse:
    """
    Mark a specific notification as read.

    Updates the notification's read_at timestamp to the current time.

    Path Parameters:
    - notification_id: UUID of the notification to mark as read

    Authorization:
    - Requires authentication (JWT token)
    - User can only mark their own notifications as read

    Returns:
    - Updated notification object with read_at timestamp set

    Security:
    - 403 Forbidden if notification belongs to another user
    - 404 Not Found if notification doesn't exist
    """
    service = NotificationService(db)
    notification = await service.mark_as_read(notification_id, user_id)

    if notification is None:
        raise HTTPException(
            status_code=404,
            detail="Notification not found or access denied",
        )

    return NotificationResponse.model_validate(notification)


@router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    summary="Mark all notifications as read",
    responses={
        200: {"description": "All notifications marked as read successfully"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def mark_all_notifications_as_read(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> MarkAllReadResponse:
    """
    Mark all unread notifications as read for the current user.

    Updates read_at timestamp to current time for all notifications
    where read_at IS NULL.

    Authorization:
    - Requires authentication (JWT token)
    - Only marks the authenticated user's notifications

    Returns:
    - count: Number of notifications marked as read

    Security:
    - Only affects notifications belonging to the authenticated user
    """
    service = NotificationService(db)
    count = await service.mark_all_as_read(user_id)

    return MarkAllReadResponse(count=count)
