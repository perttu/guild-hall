"""Quest endpoints for browsing and filtering published quests."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user_optional, get_db
from app.db.models import Objective, Quest, User
from app.schemas.quest import QuestDetailResponse, QuestListResponse, QuestResponse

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
    # Build base query for published quests only
    query = (
        select(Quest)
        .where(Quest.status == "published")
        .options(selectinload(Quest.category))
    )

    # Apply filters
    if category_id is not None:
        query = query.where(Quest.category_id == category_id)

    if difficulty is not None:
        query = query.where(Quest.difficulty == difficulty)

    if search is not None:
        # Case-insensitive search in title or description
        search_pattern = f"%{search}%"
        query = query.where(
            Quest.title.ilike(search_pattern) | Quest.description.ilike(search_pattern)
        )

    # Get total count matching filters
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Apply pagination
    query = query.order_by(Quest.created_at.desc()).limit(limit).offset(offset)

    # Execute query
    result = await db.execute(query)
    quests = result.scalars().all()

    # Get objectives count for each quest
    # We need to fetch objectives counts separately to avoid loading all objectives
    quest_ids = [quest.id for quest in quests]
    objectives_counts: dict[UUID, int] = {}
    if quest_ids:
        objectives_count_query = (
            select(Objective.quest_id, func.count(Objective.id))
            .where(Objective.quest_id.in_(quest_ids))
            .group_by(Objective.quest_id)
        )
        objectives_count_result = await db.execute(objectives_count_query)
        objectives_counts = {
            quest_id: count for quest_id, count in objectives_count_result.all()
        }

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
    # Query quest with category and objectives
    query = (
        select(Quest)
        .where(Quest.id == quest_id)
        .options(
            selectinload(Quest.category),
            selectinload(Quest.objectives),
        )
    )

    result = await db.execute(query)
    quest = result.scalar_one_or_none()

    if quest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quest with id {quest_id} not found",
        )

    # Check authorization for draft quests
    if quest.status == "draft":
        # If no user authenticated, deny access
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Draft quests are only accessible to GM users",
            )

        # Load user to check role
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()

        if user is None or user.role != "gm":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Draft quests are only accessible to GM users",
            )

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
