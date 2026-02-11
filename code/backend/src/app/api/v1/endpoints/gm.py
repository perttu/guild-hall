"""GM endpoints for quest management."""

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.schemas.quest import (
    QuestCreateRequest,
    QuestCreateResponse,
    QuestDetailResponse,
    QuestUpdateRequest,
)
from app.services.quest import QuestService

router = APIRouter()


@router.post(
    "/quests",
    response_model=QuestCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new quest (GM only)",
    responses={
        201: {"description": "Quest created successfully"},
        403: {"description": "User is not a GM"},
        422: {"description": "Validation error (invalid request body)"},
    },
)
async def create_quest(
    quest_data: QuestCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuestCreateResponse:
    """
    Create a new quest with objectives (GM users only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest is created with status='draft'
    - All objectives are created in the same transaction
    - category_id must reference an existing category
    - At least one objective is required

    Request Body:
    - title: Quest title (required, 1-255 chars)
    - description: Quest description (optional)
    - points: Points awarded for completion (required, >= 0)
    - difficulty: Quest difficulty (required, easy|medium|hard)
    - category_id: Category UUID (required, must exist)
    - acceptance_deadline: Deadline to accept quest (optional)
    - completion_days: Days allowed for completion (optional, >= 1)
    - objectives: Array of objectives (required, min 1)

    Returns:
    - Created quest with id, status='draft', and embedded objectives

    Raises:
    - 403 Forbidden: User is not a GM
    - 422 Unprocessable Entity: Validation error in request body
    """
    service = QuestService(db)

    # Convert objectives to dict format for service method
    objectives_data = [obj.model_dump() for obj in quest_data.objectives]

    # Create quest with objectives
    quest = await service.create_quest_with_objectives(
        user_id=user_id,
        title=quest_data.title,
        description=quest_data.description,
        points=quest_data.points,
        difficulty=quest_data.difficulty,
        category_id=quest_data.category_id,
        acceptance_deadline=quest_data.acceptance_deadline,
        completion_days=quest_data.completion_days,
        objectives_data=objectives_data,
    )

    # Sort objectives by order for response
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

    # Build response
    quest_dict = {
        "id": quest.id,
        "title": quest.title,
        "description": quest.description,
        "points": quest.points,
        "difficulty": quest.difficulty,
        "status": quest.status,
        "category": quest.category,
        "acceptance_deadline": quest.acceptance_deadline,
        "completion_days": quest.completion_days,
        "objectives": sorted_objectives,
    }

    return QuestCreateResponse.model_validate(quest_dict)


@router.put(
    "/quests/{quest_id}",
    response_model=QuestDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a quest (GM only)",
    responses={
        200: {"description": "Quest updated successfully"},
        400: {"description": "Quest is not draft (cannot edit published/archived)"},
        403: {"description": "User is not a GM"},
        404: {"description": "Quest not found"},
        422: {
            "description": "Validation error (invalid request body or category not found)"
        },
    },
)
async def update_quest(
    quest_id: UUID,
    quest_data: QuestUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuestDetailResponse:
    """
    Update a quest (GM users only, draft quests only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest must exist (returns 404 if not)
    - Quest must have status='draft' (returns 400 if published/archived)
    - Category must exist if category_id is provided (returns 422 if not)
    - Only updates fields that are provided (partial update)

    Request Body:
    - title: Quest title (optional, 1-255 chars)
    - description: Quest description (optional)
    - points: Points awarded for completion (optional, >= 0)
    - difficulty: Quest difficulty (optional, easy|medium|hard)
    - category_id: Category UUID (optional, must exist)
    - acceptance_deadline: Deadline to accept quest (optional)
    - completion_days: Days allowed for completion (optional, >= 1)

    Returns:
    - Updated quest with id, status, and embedded category and objectives

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: Quest does not exist
    - 400 Bad Request: Quest is published or archived (cannot edit)
    - 422 Unprocessable Entity: Category not found or validation error
    """
    service = QuestService(db)

    # Update quest with provided fields
    quest = await service.update_quest(
        user_id=user_id,
        quest_id=quest_id,
        title=quest_data.title,
        description=quest_data.description,
        points=quest_data.points,
        difficulty=quest_data.difficulty,
        category_id=quest_data.category_id,
        acceptance_deadline=quest_data.acceptance_deadline,
        completion_days=quest_data.completion_days,
    )

    # Sort objectives by order for response
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

    # Build response
    quest_dict = {
        "id": quest.id,
        "title": quest.title,
        "description": quest.description,
        "points": quest.points,
        "difficulty": quest.difficulty,
        "status": quest.status,
        "category": quest.category,
        "acceptance_deadline": quest.acceptance_deadline,
        "completion_days": quest.completion_days,
        "objectives": sorted_objectives,
    }

    return QuestDetailResponse.model_validate(quest_dict)


@router.post(
    "/quests/{quest_id}/publish",
    response_model=QuestDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Publish a quest (GM only)",
    responses={
        200: {"description": "Quest published successfully"},
        400: {"description": "Quest is not draft (already published or archived)"},
        403: {"description": "User is not a GM"},
        404: {"description": "Quest not found"},
    },
)
async def publish_quest(
    quest_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuestDetailResponse:
    """
    Publish a quest (draft -> published).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest must exist (returns 404 if not)
    - Quest must have status='draft' (returns 400 if not)
    - Sets status='published', making quest visible to users via GET /api/v1/quests

    Returns:
    - Updated quest with status='published'

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: Quest does not exist
    - 400 Bad Request: Quest is not draft (already published or archived)
    """
    service = QuestService(db)

    # Publish quest
    quest = await service.publish_quest(user_id=user_id, quest_id=quest_id)

    # Sort objectives by order for response
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

    # Build response
    quest_dict = {
        "id": quest.id,
        "title": quest.title,
        "description": quest.description,
        "points": quest.points,
        "difficulty": quest.difficulty,
        "status": quest.status,
        "category": quest.category,
        "acceptance_deadline": quest.acceptance_deadline,
        "completion_days": quest.completion_days,
        "objectives": sorted_objectives,
    }

    return QuestDetailResponse.model_validate(quest_dict)


@router.post(
    "/quests/{quest_id}/archive",
    response_model=QuestDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive a quest (GM only)",
    responses={
        200: {"description": "Quest archived successfully"},
        400: {"description": "Quest has active users (cannot archive)"},
        403: {"description": "User is not a GM"},
        404: {"description": "Quest not found"},
    },
)
async def archive_quest(
    quest_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuestDetailResponse:
    """
    Archive a quest.

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest must exist (returns 404 if not)
    - Cannot archive quest with active UserQuests (status='accepted') - returns 400
    - Sets status='archived'

    Returns:
    - Updated quest with status='archived'

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: Quest does not exist
    - 400 Bad Request: Quest has active users (status='accepted')
    """
    service = QuestService(db)

    # Archive quest
    quest = await service.archive_quest(user_id=user_id, quest_id=quest_id)

    # Sort objectives by order for response
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

    # Build response
    quest_dict = {
        "id": quest.id,
        "title": quest.title,
        "description": quest.description,
        "points": quest.points,
        "difficulty": quest.difficulty,
        "status": quest.status,
        "category": quest.category,
        "acceptance_deadline": quest.acceptance_deadline,
        "completion_days": quest.completion_days,
        "objectives": sorted_objectives,
    }

    return QuestDetailResponse.model_validate(quest_dict)
