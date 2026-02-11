"""GM endpoints for quest management."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.schemas.quest import QuestCreateRequest, QuestCreateResponse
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
