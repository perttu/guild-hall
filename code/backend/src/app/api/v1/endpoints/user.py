"""User endpoints for user-specific data like accepted quests."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_current_user, get_db
from app.db.models import (
    Achievement,
    EmailPreferences,
    Notification,
    Objective,
    PrivacySettings,
    Quest,
    User,
    UserAchievement,
    UserObjective,
    UserQuest,
    UserStreak,
)
from app.schemas.email_preferences import (
    EmailPreferencesResponse,
    EmailPreferencesUpdate,
)
from app.schemas.privacy import PrivacySettingsResponse, PrivacySettingsUpdate
from app.schemas.quest import (
    MyQuestResponse,
    ObjectiveProgressResponse,
    QuestDetailResponse,
    SubmitEvidenceRequest,
    UserAchievementResponse,
    UserObjectiveResponse,
)
from app.schemas.user import ProfileResponse, ProfileUpdate, UserDataExportResponse
from app.services.achievement import AchievementService
from app.services.quest import QuestService

router = APIRouter()


@router.get(
    "/profile",
    response_model=ProfileResponse,
    summary="Get user profile",
    responses={
        200: {"description": "User profile with statistics"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def get_user_profile(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ProfileResponse:
    """
    Get authenticated user's profile with statistics.

    Returns:
    - User profile: id, email, display_name, avatar_url, bio, points
    - Statistics: quests_completed, achievements_count, current_streak, skill_tier

    Authorization:
    - Requires authentication (JWT token)

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get user with tier relationship
    user_query = (
        select(User).where(User.id == user_uuid).options(selectinload(User.tier))
    )
    user_result = await db.execute(user_query)
    user = user_result.scalar_one_or_none()

    if user is None:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Count completed quests
    quests_completed_query = select(func.count(UserQuest.id)).where(
        UserQuest.user_id == user_uuid,
        UserQuest.status == "completed",
    )
    quests_completed_result = await db.execute(quests_completed_query)
    quests_completed = quests_completed_result.scalar_one()

    # Count achievements
    achievements_count_query = select(func.count(UserAchievement.user_id)).where(
        UserAchievement.user_id == user_uuid
    )
    achievements_count_result = await db.execute(achievements_count_query)
    achievements_count = achievements_count_result.scalar_one()

    # Get current streak
    streak_query = select(UserStreak).where(UserStreak.user_id == user_uuid)
    streak_result = await db.execute(streak_query)
    streak = streak_result.scalar_one_or_none()
    current_streak = streak.current_streak if streak else 0

    # Get skill tier name (tier already loaded with selectinload)
    skill_tier = user.tier.name if user.tier else None

    return ProfileResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        bio=user.bio,
        points=user.points,
        quests_completed=quests_completed,
        achievements_count=achievements_count,
        current_streak=current_streak,
        skill_tier=skill_tier,
    )


@router.put(
    "/profile",
    response_model=ProfileResponse,
    summary="Update user profile",
    responses={
        200: {"description": "Profile updated successfully"},
        401: {"description": "Unauthorized - authentication required"},
        422: {"description": "Validation error"},
    },
)
async def update_user_profile(
    profile_update: ProfileUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ProfileResponse:
    """
    Update authenticated user's profile.

    Updateable fields:
    - display_name
    - avatar_url
    - bio

    Protected fields (silently ignored if in request):
    - email, points, id, created_at

    Authorization:
    - Requires authentication (JWT token)

    Returns:
    - Updated user profile with statistics

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get user
    user_result = await db.execute(select(User).where(User.id == user_uuid))
    user = user_result.scalar_one_or_none()

    if user is None:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Update only allowed fields (silently ignore protected fields)
    if profile_update.display_name is not None:
        user.display_name = profile_update.display_name
    if profile_update.avatar_url is not None:
        user.avatar_url = profile_update.avatar_url
    if profile_update.bio is not None:
        user.bio = profile_update.bio

    # Commit changes
    await db.commit()
    await db.refresh(user)

    # Get statistics for response (same as GET endpoint)
    quests_completed_query = select(func.count(UserQuest.id)).where(
        UserQuest.user_id == user_uuid,
        UserQuest.status == "completed",
    )
    quests_completed_result = await db.execute(quests_completed_query)
    quests_completed = quests_completed_result.scalar_one()

    achievements_count_query = select(func.count(UserAchievement.user_id)).where(
        UserAchievement.user_id == user_uuid
    )
    achievements_count_result = await db.execute(achievements_count_query)
    achievements_count = achievements_count_result.scalar_one()

    streak_query = select(UserStreak).where(UserStreak.user_id == user_uuid)
    streak_result = await db.execute(streak_query)
    streak = streak_result.scalar_one_or_none()
    current_streak = streak.current_streak if streak else 0

    # Get skill tier (reload user with tier)
    user_with_tier_query = (
        select(User).where(User.id == user_uuid).options(selectinload(User.tier))
    )
    user_with_tier_result = await db.execute(user_with_tier_query)
    user_with_tier = user_with_tier_result.scalar_one()
    skill_tier = user_with_tier.tier.name if user_with_tier.tier else None

    return ProfileResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        bio=user.bio,
        points=user.points,
        quests_completed=quests_completed,
        achievements_count=achievements_count,
        current_streak=current_streak,
        skill_tier=skill_tier,
    )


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
            objectives_completed=objectives_completed,
            objectives_total=objectives_total,
            completion_percentage=completion_percentage,
        )
        items.append(my_quest)

    return items


@router.get(
    "/quests/{quest_id}/objectives",
    response_model=list[ObjectiveProgressResponse],
    summary="Get quest objectives with user progress",
    responses={
        200: {"description": "List of objectives with progress and lock status"},
        401: {"description": "Unauthorized - authentication required"},
        404: {"description": "Quest not found in user's accepted quests"},
    },
)
async def get_quest_objectives(
    quest_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[ObjectiveProgressResponse]:
    """
    Get quest objectives with user progress including unlock status.

    Returns all objectives for a quest with:
    - Objective details (title, description, evidence requirements, dependencies)
    - User progress (status, evidence, timestamps, feedback)
    - is_unlocked calculation based on dependency completion

    Unlock Logic:
    - is_unlocked=true if depends_on_id is null (no dependency)
    - is_unlocked=true if dependency objective has status='approved'
    - is_unlocked=false if dependency exists and is not approved

    Authorization:
    - Requires authentication (JWT token)
    - User must have accepted the quest (UserQuest record exists)

    Returns:
    - List of objectives sorted by order field
    - Each objective includes progress data and is_unlocked boolean
    - Returns 404 if user hasn't accepted the quest

    Raises:
    - 404 Not Found: User hasn't accepted this quest
    - 401 Unauthorized: No authentication token provided
    """
    service = QuestService(db)
    objectives_data = await service.get_quest_objectives_with_progress(
        user_id, quest_id
    )

    # Build response with is_unlocked calculation
    # First pass: create mapping of objective_id to user_objective for dependency lookup
    user_objective_map = {}
    for objective, user_objective in objectives_data:
        if user_objective is not None:
            user_objective_map[objective.id] = user_objective

    # Second pass: build response items with is_unlocked calculation
    items = []
    for objective, user_objective in objectives_data:
        # Calculate is_unlocked
        if objective.depends_on_id is None:
            # No dependency, always unlocked
            is_unlocked = True
        else:
            # Check if dependency is approved
            dependency_user_objective = user_objective_map.get(objective.depends_on_id)
            if (
                dependency_user_objective is not None
                and dependency_user_objective.status == "approved"
            ):
                is_unlocked = True
            else:
                is_unlocked = False

        # Get progress fields from UserObjective (or defaults if None)
        if user_objective is not None:
            status = user_objective.status
            evidence = user_objective.evidence
            submitted_at = user_objective.submitted_at
            reviewed_at = user_objective.reviewed_at
            feedback = user_objective.feedback
        else:
            # Default values if no UserObjective record exists yet
            status = "locked"
            evidence = None
            submitted_at = None
            reviewed_at = None
            feedback = None

        # Build response
        item = ObjectiveProgressResponse(
            id=objective.id,
            title=objective.title,
            description=objective.description,
            evidence_required=objective.evidence_required,
            evidence_type=objective.evidence_type,
            depends_on_id=objective.depends_on_id,
            order=objective.order,
            status=status,
            evidence=evidence,
            submitted_at=submitted_at,
            reviewed_at=reviewed_at,
            feedback=feedback,
            is_unlocked=is_unlocked,
        )
        items.append(item)

    return items


@router.post(
    "/objectives/{objective_id}/submit",
    response_model=UserObjectiveResponse,
    summary="Submit evidence for an objective",
    responses={
        200: {"description": "Evidence submitted successfully"},
        400: {"description": "Objective is locked (dependencies not met)"},
        404: {"description": "Objective not found or quest not accepted by user"},
        422: {"description": "Evidence validation failed"},
    },
)
async def submit_objective_evidence(
    objective_id: UUID,
    request: SubmitEvidenceRequest,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> UserObjectiveResponse:
    """
    Submit evidence for a quest objective.

    Business Rules:
    - User must have accepted the parent quest (UserQuest record exists)
    - Objective must be unlocked (no dependency or dependency is approved)
    - Evidence must not be empty/whitespace if evidence_required=true

    Creates/Updates:
    - UserObjective record with status='submitted', evidence, submitted_at=now()
    - Notifications for all GM users with type='evidence_submitted'

    Authorization:
    - Requires authentication (JWT token)
    - User must have accepted the quest containing this objective

    Returns:
    - Updated UserObjective with status='submitted'

    Raises:
    - 404 Not Found: Objective doesn't exist or user hasn't accepted quest
    - 400 Bad Request: Objective is locked (dependency not completed)
    - 422 Unprocessable Entity: Evidence is empty when required
    """
    service = QuestService(db)
    user_objective = await service.submit_objective_evidence(
        user_id, objective_id, request.evidence
    )

    return UserObjectiveResponse(
        user_id=user_objective.user_id,
        objective_id=user_objective.objective_id,
        status=user_objective.status,
        evidence=user_objective.evidence,
        submitted_at=user_objective.submitted_at,
        reviewed_at=user_objective.reviewed_at,
        feedback=user_objective.feedback,
    )


@router.get(
    "/achievements",
    response_model=list[UserAchievementResponse],
    summary="Get user's unlocked achievements",
    responses={
        200: {"description": "List of user's unlocked achievements"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def get_user_achievements(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[UserAchievementResponse]:
    """
    Get authenticated user's unlocked achievements.

    Returns achievement details with unlock timestamps:
    - Achievement details (name, description, badge_id, rarity)
    - unlocked_at timestamp

    Sorting:
    - Results sorted by unlocked_at descending (most recent first)

    Authorization:
    - Requires authentication (JWT token)
    - Returns only the authenticated user's achievements

    Returns:
    - List of unlocked achievement records with details
    - Empty array if user has no achievements
    """
    service = AchievementService(db)
    achievements_data = await service.get_user_achievements(user_id)

    # Build response
    items = []
    for achievement, unlocked_at in achievements_data:
        item = UserAchievementResponse(
            id=achievement.id,
            name=achievement.name,
            description=achievement.description,
            badge_id=achievement.badge_id,
            rarity=achievement.rarity,
            unlocked_at=unlocked_at,
        )
        items.append(item)

    return items


@router.get(
    "/privacy",
    response_model=PrivacySettingsResponse,
    summary="Get user privacy settings",
    responses={
        200: {"description": "User privacy settings"},
        401: {"description": "Unauthorized - authentication required"},
        404: {"description": "Privacy settings not found (auto-create recommended)"},
    },
)
async def get_privacy_settings(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> PrivacySettingsResponse:
    """
    Get authenticated user's privacy settings.

    Returns privacy settings for controlling profile and leaderboard visibility:
    - profile_public: Whether profile is publicly visible
    - show_on_leaderboard: Whether user appears on leaderboard

    Authorization:
    - Requires authentication (JWT token)

    Returns:
    - Privacy settings with current values
    - If no settings exist, creates default settings (both true)

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get privacy settings
    privacy_query = select(PrivacySettings).where(PrivacySettings.user_id == user_uuid)
    privacy_result = await db.execute(privacy_query)
    privacy_settings = privacy_result.scalar_one_or_none()

    # If no privacy settings exist, create defaults
    if privacy_settings is None:
        privacy_settings = PrivacySettings(
            user_id=user_uuid,
            profile_public=True,
            show_on_leaderboard=True,
        )
        db.add(privacy_settings)
        await db.commit()
        await db.refresh(privacy_settings)

    return PrivacySettingsResponse(
        user_id=privacy_settings.user_id,
        profile_public=privacy_settings.profile_public,
        show_on_leaderboard=privacy_settings.show_on_leaderboard,
    )


@router.put(
    "/privacy",
    response_model=PrivacySettingsResponse,
    summary="Update user privacy settings",
    responses={
        200: {"description": "Privacy settings updated successfully"},
        401: {"description": "Unauthorized - authentication required"},
        422: {"description": "Validation error"},
    },
)
async def update_privacy_settings(
    privacy_update: PrivacySettingsUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> PrivacySettingsResponse:
    """
    Update authenticated user's privacy settings.

    Updateable fields:
    - profile_public: Whether profile is publicly visible
    - show_on_leaderboard: Whether user appears on leaderboard

    Authorization:
    - Requires authentication (JWT token)

    Returns:
    - Updated privacy settings

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get or create privacy settings
    privacy_query = select(PrivacySettings).where(PrivacySettings.user_id == user_uuid)
    privacy_result = await db.execute(privacy_query)
    privacy_settings = privacy_result.scalar_one_or_none()

    if privacy_settings is None:
        # Create new settings with defaults, then update
        privacy_settings = PrivacySettings(
            user_id=user_uuid,
            profile_public=True,
            show_on_leaderboard=True,
        )
        db.add(privacy_settings)

    # Update fields
    if privacy_update.profile_public is not None:
        privacy_settings.profile_public = privacy_update.profile_public
    if privacy_update.show_on_leaderboard is not None:
        privacy_settings.show_on_leaderboard = privacy_update.show_on_leaderboard

    # Commit changes
    await db.commit()
    await db.refresh(privacy_settings)

    return PrivacySettingsResponse(
        user_id=privacy_settings.user_id,
        profile_public=privacy_settings.profile_public,
        show_on_leaderboard=privacy_settings.show_on_leaderboard,
    )


@router.get(
    "/email-preferences",
    response_model=EmailPreferencesResponse,
    summary="Get user email preferences",
    responses={
        200: {"description": "User email notification preferences"},
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def get_email_preferences(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> EmailPreferencesResponse:
    """
    Get authenticated user's email notification preferences.

    Returns email preferences for controlling notification emails:
    - weekly_progress_enabled: Whether weekly progress summary emails are sent
    - per_event_enabled: Whether per-event notification emails are sent

    Authorization:
    - Requires authentication (JWT token)

    Returns:
    - Email preferences with current values
    - If no preferences exist, creates default preferences (both true)

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get email preferences
    email_prefs_query = select(EmailPreferences).where(
        EmailPreferences.user_id == user_uuid
    )
    email_prefs_result = await db.execute(email_prefs_query)
    email_prefs = email_prefs_result.scalar_one_or_none()

    # If no email preferences exist, create defaults
    if email_prefs is None:
        email_prefs = EmailPreferences(
            user_id=user_uuid,
            weekly_progress_enabled=True,
            per_event_enabled=True,
        )
        db.add(email_prefs)
        await db.commit()
        await db.refresh(email_prefs)

    return EmailPreferencesResponse(
        user_id=email_prefs.user_id,
        weekly_progress_enabled=email_prefs.weekly_progress_enabled,
        per_event_enabled=email_prefs.per_event_enabled,
    )


@router.put(
    "/email-preferences",
    response_model=EmailPreferencesResponse,
    summary="Update user email preferences",
    responses={
        200: {"description": "Email preferences updated successfully"},
        401: {"description": "Unauthorized - authentication required"},
        422: {"description": "Validation error"},
    },
)
async def update_email_preferences(
    email_prefs_update: EmailPreferencesUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> EmailPreferencesResponse:
    """
    Update authenticated user's email notification preferences.

    Updateable fields:
    - weekly_progress_enabled: Whether weekly progress summary emails are sent
    - per_event_enabled: Whether per-event notification emails are sent

    Authorization:
    - Requires authentication (JWT token)

    Returns:
    - Updated email preferences

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)

    # Get or create email preferences
    email_prefs_query = select(EmailPreferences).where(
        EmailPreferences.user_id == user_uuid
    )
    email_prefs_result = await db.execute(email_prefs_query)
    email_prefs = email_prefs_result.scalar_one_or_none()

    if email_prefs is None:
        # Create new preferences with defaults, then update
        email_prefs = EmailPreferences(
            user_id=user_uuid,
            weekly_progress_enabled=True,
            per_event_enabled=True,
        )
        db.add(email_prefs)

    # Update fields
    if email_prefs_update.weekly_progress_enabled is not None:
        email_prefs.weekly_progress_enabled = email_prefs_update.weekly_progress_enabled
    if email_prefs_update.per_event_enabled is not None:
        email_prefs.per_event_enabled = email_prefs_update.per_event_enabled

    # Commit changes
    await db.commit()
    await db.refresh(email_prefs)

    return EmailPreferencesResponse(
        user_id=email_prefs.user_id,
        weekly_progress_enabled=email_prefs.weekly_progress_enabled,
        per_event_enabled=email_prefs.per_event_enabled,
    )


@router.get(
    "/export",
    response_model=UserDataExportResponse,
    summary="Export all user data (GDPR)",
    responses={
        200: {
            "description": "Complete user data export in JSON format",
            "content": {
                "application/json": {
                    "example": {
                        "user": {"id": "uuid", "email": "user@example.com"},
                        "quests": [],
                        "objectives": [],
                        "achievements": [],
                        "notifications": [],
                        "privacy_settings": None,
                        "email_preferences": None,
                        "streak": None,
                        "exported_at": "2026-02-11T12:00:00Z",
                    }
                }
            },
        },
        401: {"description": "Unauthorized - authentication required"},
    },
)
async def export_user_data(
    response: Response,
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> UserDataExportResponse:
    """
    Export all user personal data in JSON format (GDPR compliance).

    Returns complete user data including:
    - User profile (excluding hashed_password)
    - User quests with quest details
    - User objectives with objective details
    - User achievements with achievement details
    - Notifications
    - Privacy settings
    - Email preferences
    - Activity streak

    Headers:
    - Content-Disposition: Sets filename for download as user_data_export_[timestamp].json

    Authorization:
    - Requires authentication (JWT token)
    - Returns only the authenticated user's data

    Returns:
    - Complete JSON export of all user-related data
    - Empty arrays for missing data (never null)
    - exported_at timestamp in ISO 8601 format

    Raises:
    - 401 Unauthorized: No authentication token provided
    """
    user_uuid = UUID(user_id)
    exported_at = datetime.now(UTC)

    # Set Content-Disposition header for file download
    timestamp_str = exported_at.strftime("%Y%m%d_%H%M%S")
    response.headers["Content-Disposition"] = (
        f'attachment; filename="user_data_export_{timestamp_str}.json"'
    )

    # Get user profile (exclude hashed_password)
    user_query = (
        select(User).where(User.id == user_uuid).options(selectinload(User.tier))
    )
    user_result = await db.execute(user_query)
    user = user_result.scalar_one_or_none()

    if user is None:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Build user profile dict (exclude hashed_password for security)
    user_data = {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
        "bio": user.bio,
        "role": user.role,
        "points": user.points,
        "tier_id": str(user.tier_id) if user.tier_id else None,
        "tier_name": user.tier.name if user.tier else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
    }

    # Get user quests with quest details
    user_quests_query = (
        select(UserQuest, Quest)
        .join(Quest, UserQuest.quest_id == Quest.id)
        .where(UserQuest.user_id == user_uuid)
        .options(selectinload(Quest.objectives))
    )
    user_quests_result = await db.execute(user_quests_query)
    user_quests_data = user_quests_result.all()

    quests = []
    for user_quest, quest in user_quests_data:
        quest_dict = {
            "user_quest_id": str(user_quest.user_id) + "_" + str(user_quest.quest_id),
            "quest_id": str(quest.id),
            "quest_title": quest.title,
            "quest_description": quest.description,
            "quest_points": quest.points,
            "quest_difficulty": quest.difficulty,
            "quest_status": quest.status,
            "user_status": user_quest.status,
            "accepted_at": (
                user_quest.accepted_at.isoformat() if user_quest.accepted_at else None
            ),
            "deadline": user_quest.deadline.isoformat()
            if user_quest.deadline
            else None,
            "completed_at": (
                user_quest.completed_at.isoformat() if user_quest.completed_at else None
            ),
        }
        quests.append(quest_dict)

    # Get user objectives with objective details
    user_objectives_query = (
        select(UserObjective, Objective)
        .join(Objective, UserObjective.objective_id == Objective.id)
        .where(UserObjective.user_id == user_uuid)
    )
    user_objectives_result = await db.execute(user_objectives_query)
    user_objectives_data = user_objectives_result.all()

    objectives = []
    for user_objective, objective in user_objectives_data:
        objective_dict = {
            "user_objective_id": str(user_objective.user_id)
            + "_"
            + str(user_objective.objective_id),
            "objective_id": str(objective.id),
            "objective_title": objective.title,
            "objective_description": objective.description,
            "quest_id": str(objective.quest_id),
            "status": user_objective.status,
            "evidence": user_objective.evidence,
            "submitted_at": (
                user_objective.submitted_at.isoformat()
                if user_objective.submitted_at
                else None
            ),
            "reviewed_at": (
                user_objective.reviewed_at.isoformat()
                if user_objective.reviewed_at
                else None
            ),
            "feedback": user_objective.feedback,
        }
        objectives.append(objective_dict)

    # Get user achievements with achievement details
    user_achievements_query = (
        select(UserAchievement, Achievement)
        .join(Achievement, UserAchievement.achievement_id == Achievement.id)
        .where(UserAchievement.user_id == user_uuid)
    )
    user_achievements_result = await db.execute(user_achievements_query)
    user_achievements_data = user_achievements_result.all()

    achievements = []
    for user_achievement, achievement in user_achievements_data:
        achievement_dict = {
            "achievement_id": str(achievement.id),
            "achievement_name": achievement.name,
            "achievement_description": achievement.description,
            "badge_id": str(achievement.badge_id) if achievement.badge_id else None,
            "rarity": achievement.rarity,
            "unlocked_at": (
                user_achievement.unlocked_at.isoformat()
                if user_achievement.unlocked_at
                else None
            ),
        }
        achievements.append(achievement_dict)

    # Get notifications
    notifications_query = select(Notification).where(Notification.user_id == user_uuid)
    notifications_result = await db.execute(notifications_query)
    notifications_data = notifications_result.scalars().all()

    notifications = []
    for notification in notifications_data:
        notification_dict = {
            "id": str(notification.id),
            "type": notification.type,
            "message": notification.message,
            "read_at": (
                notification.read_at.isoformat() if notification.read_at else None
            ),
            "created_at": (
                notification.created_at.isoformat() if notification.created_at else None
            ),
        }
        notifications.append(notification_dict)

    # Get privacy settings
    privacy_query = select(PrivacySettings).where(PrivacySettings.user_id == user_uuid)
    privacy_result = await db.execute(privacy_query)
    privacy_settings = privacy_result.scalar_one_or_none()

    privacy_data = None
    if privacy_settings:
        privacy_data = {
            "profile_public": privacy_settings.profile_public,
            "show_on_leaderboard": privacy_settings.show_on_leaderboard,
        }

    # Get email preferences
    email_prefs_query = select(EmailPreferences).where(
        EmailPreferences.user_id == user_uuid
    )
    email_prefs_result = await db.execute(email_prefs_query)
    email_prefs = email_prefs_result.scalar_one_or_none()

    email_prefs_data = None
    if email_prefs:
        email_prefs_data = {
            "weekly_progress_enabled": email_prefs.weekly_progress_enabled,
            "per_event_enabled": email_prefs.per_event_enabled,
        }

    # Get user streak
    streak_query = select(UserStreak).where(UserStreak.user_id == user_uuid)
    streak_result = await db.execute(streak_query)
    streak = streak_result.scalar_one_or_none()

    streak_data = None
    if streak:
        streak_data = {
            "current_streak": streak.current_streak,
            "longest_streak": streak.longest_streak,
            "last_activity_date": (
                streak.last_activity_date.isoformat()
                if streak.last_activity_date
                else None
            ),
        }

    return UserDataExportResponse(
        user=user_data,
        quests=quests,
        objectives=objectives,
        achievements=achievements,
        notifications=notifications,
        privacy_settings=privacy_data,
        email_preferences=email_prefs_data,
        streak=streak_data,
        exported_at=exported_at,
    )
