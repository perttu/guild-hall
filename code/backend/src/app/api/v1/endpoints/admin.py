"""Admin endpoints for user and system management."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.schemas.auth import RoleAssignmentRequest, UserResponse
from app.services.role import RoleService

router = APIRouter()


@router.post(
    "/users/{user_id}/roles",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign role to user (Admin only)",
    responses={
        200: {
            "description": "Role assigned successfully, user returned with updated roles"
        },
        403: {"description": "User is not an admin"},
        404: {"description": "User not found"},
        400: {"description": "Invalid role value"},
    },
)
async def assign_user_role(
    user_id: UUID,
    request: RoleAssignmentRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> UserResponse:
    """
    Assign a role to a user (admin only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Target user must exist (returns 404 if not)
    - Role must be one of: 'user', 'gm', 'admin' (validated by schema and DB constraint)
    - If user already has the role, operation is idempotent (returns success)
    - Creates/updates user_roles table record linking user to role

    Path Parameters:
    - user_id: UUID of the user to assign role to

    Request Body:
    - role: Role to assign ('user'|'gm'|'admin')

    Returns:
    - UserResponse with updated roles array showing all assigned roles

    Raises:
    - 403 Forbidden: Current user is not an admin
    - 404 Not Found: Target user does not exist
    - 400 Bad Request: Invalid role value
    """
    role_service = RoleService(db)
    current_user_uuid = UUID(current_user_id)

    # Assign role (idempotent operation)
    user, roles = await role_service.assign_role(
        user_id=user_id,
        role=request.role,
        granted_by=current_user_uuid,
    )

    # Build response with roles array
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        role=user.role,  # Legacy single role field
        roles=roles,  # New roles array
        points=user.points,
        created_at=user.created_at,
    )
