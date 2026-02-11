"""Quest endpoints for browsing and filtering published quests."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_current_user_optional, get_db
from app.schemas.quest import (
    AcceptQuestRequest,
    AchievementResponse,
    QuestCompletionResponse,
    QuestDetailResponse,
    QuestListResponse,
    QuestResponse,
    UserQuestResponse,
)
from app.services.quest import QuestService

router = APIRouter()


@router.get(
    "",
    response_model=QuestListResponse,
    summary="List published quests",
    responses={
        200: {"description": "List of published quests"},
        422: {"description": "Validation error (invalid UUID format)"},
    },
)
async def list_quests(
    category_id: UUID | None = Query(None, description="Filter by category UUID"),
    difficulty: str | None = Query(
        None,
        description="Filter by difficulty (easy|medium|hard)",
        pattern="^(easy|medium|hard)$",
    ),
    search: str | None = Query(
        None, description="Search in title or description (case-insensitive)"
    ),
    limit: int = Query(
        20,
        ge=1,
        le=100,
        description="Number of items per page (max 100)",
    ),
    offset: int = Query(
        0,
        ge=0,
        description="Number of items to skip",
    ),
    db: AsyncSession = Depends(get_db),
) -> QuestListResponse:
    """
    List published quests with filtering and pagination.

    Filters:
    - category_id: Only return quests in this category
    - difficulty: Only return quests with this difficulty level
    - search: Case-insensitive search in title or description

    Pagination:
    - limit: Number of items per page (default 20, max 100)
    - offset: Number of items to skip (default 0)

    Returns:
    - items: List of quest objects with category and objectives_count
    - total: Total count of quests matching filters
    - limit: Applied limit value
    - offset: Applied offset value
    """
    service = QuestService(db)
    quests, total, objectives_counts = await service.get_published_quests(
        category_id=category_id,
        difficulty=difficulty,
        search=search,
        limit=limit,
        offset=offset,
    )

    # Build response items with objectives_count
    items = []
    for quest in quests:
        quest_dict = {
            "id": quest.id,
            "title": quest.title,
            "description": quest.description,
            "points": quest.points,
            "difficulty": quest.difficulty,
            "category": quest.category,
            "objectives_count": objectives_counts.get(quest.id, 0),
            "acceptance_deadline": quest.acceptance_deadline,
            "completion_days": quest.completion_days,
        }
        items.append(QuestResponse.model_validate(quest_dict))

    return QuestListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{quest_id}",
    response_model=QuestDetailResponse,
    summary="Get quest details",
    responses={
        200: {"description": "Quest details with objectives"},
        403: {"description": "Draft quest access denied (requires GM role)"},
        404: {"description": "Quest not found"},
    },
)
async def get_quest_detail(
    quest_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_optional),
) -> QuestDetailResponse:
    """
    Get complete quest details including objectives and category.

    Authorization:
    - Published quests: Public access (no authentication required)
    - Draft quests: Only accessible to GM users (returns 403 otherwise)

    Returns:
    - Quest with all fields
    - Full list of objectives with dependencies
    - Category information

    Raises:
    - 404 Not Found: Quest does not exist
    - 403 Forbidden: Draft quest accessed by non-GM user
    """
    service = QuestService(db)
    quest = await service.get_quest_by_id(quest_id, user_id)

    # Sort objectives by order and convert to response schema
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

    # Build response with proper schema validation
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

    return QuestDetailResponse.model_validate(quest_dict)


@router.post(
    "/{quest_id}/accept",
    response_model=UserQuestResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept a quest",
    responses={
        200: {"description": "Quest accepted successfully"},
        400: {
            "description": "Quest not available, deadline passed, or already accepted"
        },
        404: {"description": "Quest not found"},
    },
)
async def accept_quest(
    quest_id: UUID,
    request: AcceptQuestRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> UserQuestResponse:
    """
    Accept a quest and create UserQuest record.

    Business Rules:
    - Quest must exist and have status='published'
    - acceptance_deadline must not have passed (if set)
    - User must not have already accepted this quest
    - If quest is exclusive, exclusive_code must match

    Creates:
    - UserQuest record with status='accepted', accepted_at=now(), calculated deadline
    - Notification for user with type='quest_accepted'

    Returns:
    - UserQuest with embedded quest details and calculated deadline

    Raises:
    - 404 Not Found: Quest does not exist
    - 400 Bad Request: Quest not published, deadline passed, already accepted, or invalid code
    """
    service = QuestService(db)
    user_quest = await service.accept_quest(user_id, quest_id, request.exclusive_code)

    # Load quest with related data for response
    quest = await service.get_quest_by_id(quest_id, user_id)

    # Sort objectives by order
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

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

    # accept_quest always sets deadline, so we can safely assert it's not None
    assert user_quest.deadline is not None, "Deadline should be set by accept_quest"

    return UserQuestResponse(
        id=user_quest.id,
        user_id=user_quest.user_id,
        quest_id=user_quest.quest_id,
        status=user_quest.status,
        accepted_at=user_quest.accepted_at,
        deadline=user_quest.deadline,
        extended_deadline=user_quest.extended_deadline,
        extension_requested=user_quest.extension_requested,
        extension_granted=user_quest.extension_granted,
        quest=quest_detail,
    )


@router.post(
    "/{quest_id}/complete",
    response_model=QuestCompletionResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete a quest",
    responses={
        200: {"description": "Quest completed successfully"},
        400: {
            "description": "Quest not completable (already done, abandoned, or objectives incomplete)"
        },
        404: {"description": "Quest not found or not accepted by user"},
    },
)
async def complete_quest(
    quest_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuestCompletionResponse:
    """
    Complete a quest after validating all objectives are done.

    Business Rules:
    - All objectives with evidence_required=true must have status='approved'
    - Quest must be accepted by user (UserQuest exists)
    - Quest cannot already be completed or abandoned
    - Awards quest.points to user (atomic increment)
    - Checks for newly unlocked achievements
    - Creates completion notification

    Returns:
    - Completed UserQuest with embedded quest details
    - Points earned from this quest
    - List of achievements unlocked (empty list if none)

    Raises:
    - 404 Not Found: Quest not found or user hasn't accepted it
    - 400 Bad Request: Quest already completed, abandoned, or objectives incomplete
    """
    service = QuestService(db)
    user_quest, points_earned, achievements = await service.complete_quest(
        user_id, quest_id
    )

    # Load quest with related data for response
    quest = await service.get_quest_by_id(quest_id, user_id)

    # Sort objectives by order
    sorted_objectives = sorted(quest.objectives, key=lambda obj: obj.order)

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

    # Build UserQuestResponse
    # completed_at is set by complete_quest, so it's not None
    assert user_quest.completed_at is not None
    assert user_quest.deadline is not None

    user_quest_response = UserQuestResponse(
        id=user_quest.id,
        user_id=user_quest.user_id,
        quest_id=user_quest.quest_id,
        status=user_quest.status,
        accepted_at=user_quest.accepted_at,
        deadline=user_quest.deadline,
        quest=quest_detail,
    )

    # Build achievement responses
    achievement_responses = [
        AchievementResponse.model_validate(achievement) for achievement in achievements
    ]

    return QuestCompletionResponse(
        user_quest=user_quest_response,
        points_earned=points_earned,
        achievements_unlocked=achievement_responses,
    )
