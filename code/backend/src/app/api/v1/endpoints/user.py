"""User endpoints for user-specific data like accepted quests."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.schemas.quest import MyQuestResponse, QuestDetailResponse
from app.services.quest import QuestService

router = APIRouter()


@router.get(
    "/quests",
    response_model=list[MyQuestResponse],
    summary="Get user's accepted quests with progress",
    responses={
        200: {"description": "List of user's quests with progress information"},
        400: {"description": "Invalid status filter"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def get_my_quests(
    status: str | None = Query(
        None,
        description="Filter by status (accepted|in_progress|completed|abandoned)",
        pattern="^(accepted|in_progress|completed|abandoned)$",
    ),
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[MyQuestResponse]:
    """
    Get authenticated user's accepted quests with progress information.

    Calculates:
    - objectives_completed: Number of objectives with status='approved'
    - objectives_total: Total number of objectives in quest
    - completion_percentage: Percentage of objectives completed (0-100)

    Filters:
    - status: Optional filter by UserQuest status

    Sorting:
    - Results sorted by accepted_at descending (most recent first)

    Authorization:
    - Requires authentication (JWT token)
    - Returns only the authenticated user's quests

    Returns:
    - List of user quest records with embedded quest details and progress
    - Empty array if user has no accepted quests
    """
    service = QuestService(db)
    user_quests_data = await service.get_user_quests(user_id, status)

    # Build response with progress calculations
    items = []
    for user_quest, quest, objectives_completed, objectives_total in user_quests_data:
        # Calculate completion percentage
        if objectives_total > 0:
            completion_percentage = int((objectives_completed / objectives_total) * 100)
        else:
            # Quest with no objectives is considered 0% complete
            completion_percentage = 0

        # Sort objectives by order
        sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

        # Build quest detail response
        quest_dict = {
            "id": quest.id,
            "title": quest.title,
            "description": quest.description,
            "points": quest.points,
            "difficulty": quest.difficulty,
            "status": quest.status,
            "category": quest.category,
            "objectives": sorted_objectives,
            "acceptance_deadline": quest.acceptance_deadline,
            "completion_days": quest.completion_days,
        }
        quest_detail = QuestDetailResponse.model_validate(quest_dict)

        # Build my quest response
        my_quest = MyQuestResponse(
            user_id=user_quest.user_id,
            quest_id=user_quest.quest_id,
            status=user_quest.status,
            accepted_at=user_quest.accepted_at,
            deadline=user_quest.deadline,
            quest=quest_detail,
            objectives_completed=objectives_completed,
            objectives_total=objectives_total,
            completion_percentage=completion_percentage,
        )
        items.append(my_quest)

    return items
