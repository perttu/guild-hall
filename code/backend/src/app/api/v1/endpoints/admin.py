"""Admin endpoints for user and system management."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.schemas.auth import RoleAssignmentRequest, UserResponse
from app.schemas.category import (
    CategoryCreateRequest,
    CategoryDetailResponse,
    CategoryUpdateRequest,
    ChapterCreateRequest,
    ChapterDetailResponse,
    ChapterUpdateRequest,
)
from app.services.category import CategoryService, ChapterService
from app.services.role import RoleService

router = APIRouter()


@router.post(
    "/users/{user_id}/roles",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Assign role to user (Admin only)",
    responses={
        200: {
            "description": (
                "Role assigned successfully, user returned with updated roles"
            )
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


# Category Management Endpoints


@router.post(
    "/categories",
    response_model=CategoryDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new category (Admin only)",
    responses={
        201: {"description": "Category created successfully"},
        400: {"description": "Category with this name already exists"},
        403: {"description": "User is not an admin"},
    },
)
async def create_category(
    request: CategoryCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> CategoryDetailResponse:
    """
    Create a new quest category (admin only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Category name must be unique (case-insensitive)
    - Name is required, icon and description are optional

    Request Body:
    - name: Category name (required, 1-100 chars, must be unique)
    - icon: Category icon identifier (optional, max 100 chars)
    - description: Category description (optional)

    Returns:
    - Created category with id, timestamps, and all fields

    Raises:
    - 403 Forbidden: User is not an admin
    - 400 Bad Request: Category with this name already exists
    """
    service = CategoryService(db)
    category = await service.create_category(
        name=request.name,
        icon=request.icon,
        description=request.description,
    )
    return CategoryDetailResponse.model_validate(category)


@router.put(
    "/categories/{category_id}",
    response_model=CategoryDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a category (Admin only)",
    responses={
        200: {"description": "Category updated successfully"},
        400: {"description": "Category name already exists"},
        403: {"description": "User is not an admin"},
        404: {"description": "Category not found"},
    },
)
async def update_category(
    category_id: UUID,
    request: CategoryUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> CategoryDetailResponse:
    """
    Update a category (admin only, partial update).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Category must exist (returns 404 if not)
    - If name is updated, new name must be unique (case-insensitive)
    - All fields are optional (partial update)

    Path Parameters:
    - category_id: UUID of the category to update

    Request Body:
    - name: New category name (optional, 1-100 chars, must be unique)
    - icon: New category icon (optional, max 100 chars)
    - description: New category description (optional)

    Returns:
    - Updated category with all fields

    Raises:
    - 403 Forbidden: User is not an admin
    - 404 Not Found: Category does not exist
    - 400 Bad Request: New name already exists for another category
    """
    service = CategoryService(db)
    category = await service.update_category(
        category_id=category_id,
        name=request.name,
        icon=request.icon,
        description=request.description,
    )
    return CategoryDetailResponse.model_validate(category)


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a category (Admin only)",
    responses={
        204: {"description": "Category deleted successfully"},
        400: {"description": "Category has associated quests (cannot delete)"},
        403: {"description": "User is not an admin"},
        404: {"description": "Category not found"},
    },
)
async def delete_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> None:
    """
    Delete a category if it has no associated quests (admin only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Category must exist (returns 404 if not)
    - Cannot delete category with associated quests (returns 400)
    - Quest protection prevents accidental data loss

    Path Parameters:
    - category_id: UUID of the category to delete

    Returns:
    - 204 No Content on successful deletion

    Raises:
    - 403 Forbidden: User is not an admin
    - 404 Not Found: Category does not exist
    - 400 Bad Request: Category has associated quests (deletion blocked)
    """
    service = CategoryService(db)
    await service.delete_category(category_id=category_id)


# Chapter Management Endpoints


@router.post(
    "/chapters",
    response_model=ChapterDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new chapter (Admin only)",
    responses={
        201: {"description": "Chapter created successfully"},
        400: {"description": "Chapter with this name already exists"},
        403: {"description": "User is not an admin"},
    },
)
async def create_chapter(
    request: ChapterCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> ChapterDetailResponse:
    """
    Create a new chapter (admin only).

    Note: Chapters are part of the multi-tenancy system (Future feature).
    This endpoint creates the chapter but it is not yet integrated with
    quests, users, or other entities.

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Chapter name must be unique (case-insensitive)
    - Name is required, icon and description are optional

    Request Body:
    - name: Chapter name (required, 1-100 chars, must be unique)
    - icon: Chapter icon identifier (optional, max 100 chars)
    - description: Chapter description (optional)

    Returns:
    - Created chapter with id, timestamps, and all fields

    Raises:
    - 403 Forbidden: User is not an admin
    - 400 Bad Request: Chapter with this name already exists
    """
    service = ChapterService(db)
    chapter = await service.create_chapter(
        name=request.name,
        icon=request.icon,
        description=request.description,
    )
    return ChapterDetailResponse.model_validate(chapter)


@router.put(
    "/chapters/{chapter_id}",
    response_model=ChapterDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a chapter (Admin only)",
    responses={
        200: {"description": "Chapter updated successfully"},
        400: {"description": "Chapter name already exists"},
        403: {"description": "User is not an admin"},
        404: {"description": "Chapter not found"},
    },
)
async def update_chapter(
    chapter_id: UUID,
    request: ChapterUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> ChapterDetailResponse:
    """
    Update a chapter (admin only, partial update).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Chapter must exist (returns 404 if not)
    - If name is updated, new name must be unique (case-insensitive)
    - All fields are optional (partial update)

    Path Parameters:
    - chapter_id: UUID of the chapter to update

    Request Body:
    - name: New chapter name (optional, 1-100 chars, must be unique)
    - icon: New chapter icon (optional, max 100 chars)
    - description: New chapter description (optional)

    Returns:
    - Updated chapter with all fields

    Raises:
    - 403 Forbidden: User is not an admin
    - 404 Not Found: Chapter does not exist
    - 400 Bad Request: New name already exists for another chapter
    """
    service = ChapterService(db)
    chapter = await service.update_chapter(
        chapter_id=chapter_id,
        name=request.name,
        icon=request.icon,
        description=request.description,
    )
    return ChapterDetailResponse.model_validate(chapter)


@router.delete(
    "/chapters/{chapter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a chapter (Admin only)",
    responses={
        204: {"description": "Chapter deleted successfully"},
        403: {"description": "User is not an admin"},
        404: {"description": "Chapter not found"},
    },
)
async def delete_chapter(
    chapter_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_admin),
) -> None:
    """
    Delete a chapter (admin only).

    Note: Currently chapters have no relationships to other entities.
    When multi-tenancy is implemented, this will need protection logic
    similar to categories (prevent deletion if associated data exists).

    Authorization:
    - Requires authentication (JWT token)
    - User must have 'admin' role (returns 403 if not)

    Business Rules:
    - Chapter must exist (returns 404 if not)

    Path Parameters:
    - chapter_id: UUID of the chapter to delete

    Returns:
    - 204 No Content on successful deletion

    Raises:
    - 403 Forbidden: User is not an admin
    - 404 Not Found: Chapter does not exist
    """
    service = ChapterService(db)
    await service.delete_chapter(chapter_id=chapter_id)
