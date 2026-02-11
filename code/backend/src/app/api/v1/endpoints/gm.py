"""GM endpoints for quest management."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_gm
from app.schemas.quest import (
    EvidenceQueueItemResponse,
    EvidenceQueueResponse,
    EvidenceReviewResponse,
    ExtendQuestRequest,
    ExtendQuestResponse,
    QuestCreateRequest,
    QuestCreateResponse,
    QuestDetailResponse,
    QuestUpdateRequest,
    RejectEvidenceRequest,
    UserObjectiveResponse,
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
    user_id: str = Depends(require_gm),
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
            "description": (
                "Validation error (invalid request body or category not found)"
            )
        },
    },
)
async def update_quest(
    quest_id: UUID,
    quest_data: QuestUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(require_gm),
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
    user_id: str = Depends(require_gm),
) -> QuestDetailResponse:
    """
    Publish a quest (draft -> published).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest must exist (returns 404 if not)
    - Quest must have status='draft' (returns 400 if not)
    - Sets status='published', making quest visible to users via
      GET /api/v1/quests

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
    user_id: str = Depends(require_gm),
) -> QuestDetailResponse:
    """
    Archive a quest.

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Quest must exist (returns 404 if not)
    - Cannot archive quest with active UserQuests
      (status='accepted') - returns 400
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


@router.get(
    "/evidence/queue",
    response_model=EvidenceQueueResponse,
    status_code=status.HTTP_200_OK,
    summary="Get evidence review queue (GM only)",
    responses={
        200: {"description": "Evidence queue retrieved successfully"},
        403: {"description": "User is not a GM"},
    },
)
async def get_evidence_queue(
    quest_id: UUID | None = Query(None, description="Filter by quest UUID"),
    user_id: UUID | None = Query(None, description="Filter by user UUID"),
    limit: int = Query(20, ge=1, le=100, description="Number of items per page"),
    offset: int = Query(0, ge=0, description="Number of items to skip"),
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_gm),
) -> EvidenceQueueResponse:
    """
    Get evidence submissions awaiting review (GM users only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - Returns all UserObjective records with status='submitted'
    - Includes user details, quest title, objective title for context
    - Sorted by submitted_at ascending (FIFO - oldest first)
    - Supports filtering by quest_id and/or user_id
    - Supports pagination with limit/offset

    Query Parameters:
    - quest_id: Optional filter by quest UUID
    - user_id: Optional filter by user UUID
    - limit: Number of items per page (default 20, max 100)
    - offset: Number of items to skip (default 0)

    Returns:
    - Paginated list of evidence submissions with user, quest,
      and objective context
    - Total count of items matching filters

    Raises:
    - 403 Forbidden: User is not a GM
    """
    service = QuestService(db)

    # Get evidence queue with filters
    items_data, total = await service.get_evidence_queue(
        user_id=current_user_id,
        quest_filter=quest_id,
        user_filter=user_id,
        limit=limit,
        offset=offset,
    )

    # Convert dict items to Pydantic models
    items = [EvidenceQueueItemResponse.model_validate(item) for item in items_data]

    return EvidenceQueueResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/evidence/{user_id}/{objective_id}/approve",
    response_model=EvidenceReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve submitted evidence (GM only)",
    responses={
        200: {
            "description": (
                "Evidence approved successfully, dependent objectives unlocked"
            )
        },
        400: {"description": "Evidence not in submitted state"},
        403: {"description": "User is not a GM"},
        404: {"description": "Evidence submission not found"},
    },
)
async def approve_evidence(
    user_id: UUID,
    objective_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_gm),
) -> EvidenceReviewResponse:
    """
    Approve submitted evidence and unlock dependent objectives (GM users only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - UserObjective must exist with composite key (user_id, objective_id)
    - UserObjective must have status='submitted' (returns 400 if not)
    - Sets status='approved', reviewed_at=now()
    - Creates notification for user with type='evidence_approved'
    - Checks and unlocks dependent objectives in dependency chain
    - Returns list of unlocked objective IDs

    Path Parameters:
    - user_id: User UUID who submitted the evidence
    - objective_id: Objective UUID for the evidence

    Returns:
    - Updated UserObjective with status='approved', reviewed_at set
    - List of unlocked_objectives (objective IDs that are now accessible)

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: Evidence submission not found
    - 400 Bad Request: Evidence not in submitted state
    """
    service = QuestService(db)

    # Approve evidence and get unlocked objectives
    user_objective, unlocked_objective_ids = await service.approve_evidence(
        user_id=current_user_id,
        user_obj_user_id=user_id,
        objective_id=objective_id,
    )

    # Build response
    return EvidenceReviewResponse(
        user_objective=UserObjectiveResponse.model_validate(user_objective),
        unlocked_objectives=unlocked_objective_ids,
    )


@router.post(
    "/evidence/{user_id}/{objective_id}/reject",
    response_model=EvidenceReviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Reject submitted evidence with feedback (GM only)",
    responses={
        200: {"description": ("Evidence rejected successfully with feedback stored")},
        400: {"description": ("Evidence not in submitted state or feedback missing")},
        403: {"description": "User is not a GM"},
        404: {"description": "Evidence submission not found"},
    },
)
async def reject_evidence(
    user_id: UUID,
    objective_id: UUID,
    reject_data: RejectEvidenceRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_gm),
) -> EvidenceReviewResponse:
    """
    Reject submitted evidence with feedback (GM users only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - UserObjective must exist with composite key (user_id, objective_id)
    - UserObjective must have status='submitted' (returns 400 if not)
    - Feedback is required (returns 400 if empty)
    - Sets status='rejected', reviewed_at=now(), stores feedback
    - Creates notification for user with type='evidence_rejected'
      including feedback
    - Allows user to resubmit evidence after rejection

    Path Parameters:
    - user_id: User UUID who submitted the evidence
    - objective_id: Objective UUID for the evidence

    Request Body:
    - feedback: Feedback explaining why evidence was rejected
      (required, min 1 char)

    Returns:
    - Updated UserObjective with status='rejected', reviewed_at set,
      feedback stored
    - Empty unlocked_objectives array (rejection doesn't unlock anything)

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: Evidence submission not found
    - 400 Bad Request: Evidence not in submitted state or
      feedback missing
    """
    service = QuestService(db)

    # Reject evidence with feedback
    user_objective = await service.reject_evidence(
        user_id=current_user_id,
        user_obj_user_id=user_id,
        objective_id=objective_id,
        feedback=reject_data.feedback,
    )

    # Build response
    return EvidenceReviewResponse(
        user_objective=UserObjectiveResponse.model_validate(user_objective),
        unlocked_objectives=[],  # Rejection doesn't unlock objectives
    )


@router.post(
    "/quests/{user_quest_id}/extend",
    response_model=ExtendQuestResponse,
    status_code=status.HTTP_200_OK,
    summary="Extend quest deadline (GM only)",
    responses={
        200: {"description": "Quest deadline extended successfully"},
        400: {
            "description": (
                "Quest not in accepted state or no deadline to extend or "
                "additional_days not positive"
            )
        },
        403: {"description": "User is not a GM"},
        404: {"description": "UserQuest not found"},
    },
)
async def extend_quest_deadline(
    user_quest_id: UUID,
    extend_data: ExtendQuestRequest,
    db: AsyncSession = Depends(get_db),
    current_user_id: str = Depends(require_gm),
) -> ExtendQuestResponse:
    """
    Extend deadline for a user's quest (GM users only).

    Authorization:
    - Requires authentication (JWT token)
    - User must have role='gm' (returns 403 if not)

    Business Rules:
    - UserQuest must exist with given user_quest_id
    - UserQuest must have status='accepted' (returns 400 if not)
    - Quest must have a deadline (returns 400 if deadline is None)
    - additional_days must be positive (validated by Pydantic schema,
      returns 422 if <= 0)
    - Updates deadline by adding additional_days to current deadline
    - Creates notification for user with type='extension_granted'

    Path Parameters:
    - user_quest_id: UserQuest UUID to extend

    Request Body:
    - additional_days: Number of days to add to deadline (required, must be > 0)

    Returns:
    - Updated UserQuest with new deadline and full quest details

    Raises:
    - 403 Forbidden: User is not a GM
    - 404 Not Found: UserQuest not found for given user_quest_id
    - 400 Bad Request: Quest not in accepted state, or no deadline to extend
    - 422 Unprocessable Entity: additional_days is not positive (validation error)
    """
    service = QuestService(db)

    # Extend quest deadline
    user_quest, quest = await service.extend_quest_deadline(
        gm_user_id=current_user_id,
        user_quest_id=user_quest_id,
        additional_days=extend_data.additional_days,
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

    response_dict = {
        "user_id": user_quest.user_id,
        "quest_id": user_quest.quest_id,
        "status": user_quest.status,
        "accepted_at": user_quest.accepted_at,
        "deadline": user_quest.deadline,
        "quest": quest_dict,
    }

    return ExtendQuestResponse.model_validate(response_dict)
