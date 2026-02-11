"""Quest service layer for business logic."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    Achievement,
    Notification,
    Objective,
    Quest,
    User,
    UserObjective,
    UserQuest,
)
from app.services.gamification import GamificationService
from app.services.objective import ObjectiveService


class QuestService:
    """Quest service for handling quest business logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def get_published_quests(
        self,
        category_id: UUID | None = None,
        difficulty: str | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Quest], int, dict[UUID, int]]:
        """
        Get published quests with filtering and pagination.

        Args:
            category_id: Filter by category UUID
            difficulty: Filter by difficulty (easy|medium|hard)
            search: Search in title or description (case-insensitive)
            limit: Number of items per page (max 100)
            offset: Number of items to skip

        Returns:
            Tuple of (quests, total_count, objectives_counts_dict)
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
                Quest.title.ilike(search_pattern)
                | Quest.description.ilike(search_pattern)
            )

        # Get total count matching filters
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        # Apply pagination
        query = query.order_by(Quest.created_at.desc()).limit(limit).offset(offset)

        # Execute query
        result = await self.db.execute(query)
        quests = result.scalars().all()

        # Get objectives count for each quest
        quest_ids = [quest.id for quest in quests]
        objectives_counts: dict[UUID, int] = {}
        if quest_ids:
            objectives_count_query = (
                select(Objective.quest_id, func.count(Objective.id))
                .where(Objective.quest_id.in_(quest_ids))
                .group_by(Objective.quest_id)
            )
            objectives_count_result = await self.db.execute(objectives_count_query)
            objectives_counts = {
                quest_id: count for quest_id, count in objectives_count_result.all()
            }

        return list(quests), total, objectives_counts

    async def get_quest_by_id(
        self, quest_id: UUID, user_id: str | None = None
    ) -> Quest:
        """
        Get quest by ID with authorization checks.

        Authorization:
        - Published quests: Public access (no authentication required)
        - Draft quests: Only accessible to GM users (raises 403 otherwise)

        Args:
            quest_id: Quest UUID
            user_id: Optional authenticated user ID (UUID string)

        Returns:
            Quest with category and objectives loaded

        Raises:
            HTTPException: 404 if quest not found, 403 if draft quest accessed by non-GM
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

        result = await self.db.execute(query)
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

            # Load user and check role using RoleService
            from app.services.role import RoleService

            user_uuid = UUID(user_id)
            role_service = RoleService(self.db)
            is_gm = await role_service.is_gm(user_uuid)

            if not is_gm:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Draft quests are only accessible to GM users",
                )

        return quest

    async def accept_quest(
        self, user_id: str, quest_id: UUID, exclusive_code: str | None = None
    ) -> UserQuest:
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

        Args:
            user_id: User ID (UUID string)
            quest_id: Quest UUID
            exclusive_code: Code for exclusive quests (optional)

        Returns:
            UserQuest with related quest data loaded

        Raises:
            HTTPException: 404 if quest not found,
                          400 if quest not published/deadline passed/already accepted/invalid code
        """
        # Load quest with related data
        query = (
            select(Quest)
            .where(Quest.id == quest_id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        result = await self.db.execute(query)
        quest = result.scalar_one_or_none()

        if quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest with id {quest_id} not found",
            )

        # Validate quest is published
        if quest.status != "published":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quest is not available for acceptance",
            )

        # Validate exclusive code if quest is exclusive
        if quest.is_exclusive:
            if not exclusive_code:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="This is an exclusive quest. Please provide the exclusive code.",
                )
            if exclusive_code != quest.exclusive_code:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid exclusive code.",
                )

        # Validate acceptance deadline (timezone-aware comparison)
        if quest.acceptance_deadline is not None:
            # Get current UTC time (timezone-aware)
            now_utc = datetime.now(UTC)
            # Ensure deadline is timezone-aware for comparison
            deadline = quest.acceptance_deadline
            if deadline.tzinfo is None:
                # If stored as naive, assume UTC
                deadline = deadline.replace(tzinfo=UTC)

            if now_utc > deadline:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Quest acceptance deadline has passed",
                )

        # Check if user already accepted this quest
        user_uuid = UUID(user_id)
        existing_query = select(UserQuest).where(
            UserQuest.user_id == user_uuid,
            UserQuest.quest_id == quest_id,
        )
        existing_result = await self.db.execute(existing_query)
        existing_user_quest = existing_result.scalar_one_or_none()

        if existing_user_quest is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You have already accepted this quest",
            )

        # Calculate deadline (timezone-aware)
        accepted_at = datetime.now(UTC)
        if quest.completion_days is not None:
            calculated_deadline = accepted_at + timedelta(days=quest.completion_days)
        else:
            # Default to 30 days if no completion_days specified
            calculated_deadline = accepted_at + timedelta(days=30)

        # Create UserQuest record
        user_quest = UserQuest(
            user_id=user_uuid,
            quest_id=quest_id,
            status="accepted",
            accepted_at=accepted_at,
            deadline=calculated_deadline,
        )
        self.db.add(user_quest)

        # Create notification
        notification = Notification(
            user_id=user_uuid,
            type="quest_accepted",
            message=f"You have accepted the quest: {quest.title}",
            reference_id=quest_id,
        )
        self.db.add(notification)

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(user_quest)

        return user_quest

    async def complete_quest(
        self, user_id: str, quest_id: UUID
    ) -> tuple[UserQuest, int, list[Achievement]]:
        """
        Complete a quest after validating all objectives are completed.

        Business Rules:
        - User must have accepted the quest (UserQuest exists)
        - All objectives with evidence_required=true must have status='approved'
        - Quest cannot already be completed or abandoned
        - Awards quest.points to user atomically
        - Creates completion notification
        - Checks for newly unlocked achievements

        Args:
            user_id: User ID (UUID string)
            quest_id: Quest UUID

        Returns:
            Tuple of (updated UserQuest, points_earned, achievements_unlocked)

        Raises:
            HTTPException: 404 if quest/user_quest not found,
                          400 if quest not in completable state or objectives incomplete
        """
        user_uuid = UUID(user_id)

        # Load user_quest
        query = select(UserQuest).where(
            UserQuest.user_id == user_uuid,
            UserQuest.quest_id == quest_id,
        )
        result = await self.db.execute(query)
        user_quest = result.scalar_one_or_none()

        if user_quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest {quest_id} not found for user",
            )

        # Check quest status
        if user_quest.status == "completed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quest is already completed",
            )

        if user_quest.status == "abandoned":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot complete an abandoned quest",
            )

        # Load quest with objectives
        quest_query = (
            select(Quest)
            .where(Quest.id == quest_id)
            .options(selectinload(Quest.objectives))
        )
        quest_result = await self.db.execute(quest_query)
        quest = quest_result.scalar_one_or_none()

        if quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest with id {quest_id} not found",
            )

        # Validate all required objectives are completed
        objectives_with_evidence = [
            obj for obj in quest.objectives if obj.evidence_required
        ]

        if objectives_with_evidence:
            # Get user objectives for all evidence-required objectives
            objective_ids = [obj.id for obj in objectives_with_evidence]
            user_objectives_query = select(UserObjective).where(
                UserObjective.user_id == user_uuid,
                UserObjective.objective_id.in_(objective_ids),
            )
            user_objectives_result = await self.db.execute(user_objectives_query)
            user_objectives_list = user_objectives_result.scalars().all()

            # Create mapping for checking completion
            user_objectives_map = {uo.objective_id: uo for uo in user_objectives_list}

            # Check if all evidence-required objectives are approved
            for obj in objectives_with_evidence:
                user_obj = user_objectives_map.get(obj.id)
                if user_obj is None or user_obj.status != "approved":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Not all required objectives are completed",
                    )

        # Update UserQuest status
        user_quest.status = "completed"
        user_quest.completed_at = datetime.now(UTC)

        # Award points to user via GamificationService
        # This service handles atomic updates and prevents race conditions
        gamification_service = GamificationService(self.db)
        await gamification_service.award_points(
            user_id=user_uuid,
            amount=quest.points,
            reason=f"Quest completed: {quest.title}",
            reference_id=quest_id,
        )

        # Create completion notification
        notification = Notification(
            user_id=user_uuid,
            type="quest_completed",
            message=f"Congratulations! You completed the quest '{quest.title}' and earned {quest.points} points!",
            reference_id=quest_id,
        )
        self.db.add(notification)

        # Commit quest completion changes before checking achievements
        # This ensures the quest count and points are updated before criteria evaluation
        await self.db.commit()
        await self.db.refresh(user_quest)

        # Check for newly unlocked achievements
        # Check both quest-based and point-based achievements
        quest_achievements = await gamification_service.check_and_unlock_achievements(
            user_uuid, "quest_completed"
        )
        point_achievements = await gamification_service.check_and_unlock_achievements(
            user_uuid, "points_awarded"
        )

        # Combine both lists (no duplicates since check_and_unlock prevents them)
        all_achievements = quest_achievements + point_achievements

        return user_quest, quest.points, all_achievements

    async def abandon_quest(self, user_id: str, quest_id: UUID) -> UserQuest:
        """
        Abandon a quest (placeholder for future implementation).

        Args:
            user_id: User ID (UUID string)
            quest_id: Quest UUID

        Returns:
            Updated UserQuest with status='abandoned'

        Raises:
            HTTPException: 404 if quest/user_quest not found,
                          400 if quest already completed/abandoned
        """
        user_uuid = UUID(user_id)

        # Load user_quest
        query = select(UserQuest).where(
            UserQuest.user_id == user_uuid,
            UserQuest.quest_id == quest_id,
        )
        result = await self.db.execute(query)
        user_quest = result.scalar_one_or_none()

        if user_quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest {quest_id} not found for user",
            )

        if user_quest.status == "completed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot abandon a completed quest",
            )

        if user_quest.status == "abandoned":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quest is already abandoned",
            )

        # Update status
        user_quest.status = "abandoned"
        user_quest.abandoned_at = datetime.now(UTC)

        await self.db.commit()
        await self.db.refresh(user_quest)

        return user_quest

    async def get_user_quests(
        self, user_id: str, status_filter: str | None = None
    ) -> list[
        tuple[UserQuest, Quest, int, int]
    ]:  # Returns (user_quest, quest, completed_count, total_count)
        """
        Get user's accepted quests with progress information.

        Args:
            user_id: User ID (UUID string)
            status_filter: Optional filter by status (accepted|completed|abandoned)

        Returns:
            List of tuples containing:
            - UserQuest record
            - Quest with category and objectives
            - Number of approved objectives
            - Total number of objectives

        Raises:
            HTTPException: 400 if status filter is invalid
        """
        user_uuid = UUID(user_id)

        # Validate status filter
        valid_statuses = {"accepted", "in_progress", "completed", "abandoned"}
        if status_filter is not None and status_filter not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status filter. Must be one of: {', '.join(valid_statuses)}",
            )

        # Build base query for user's quests
        query = (
            select(UserQuest, Quest)
            .join(Quest, UserQuest.quest_id == Quest.id)
            .where(UserQuest.user_id == user_uuid)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )

        # Apply status filter
        if status_filter is not None:
            query = query.where(UserQuest.status == status_filter)

        # Sort by accepted_at descending (most recent first)
        query = query.order_by(UserQuest.accepted_at.desc())

        # Execute query
        result = await self.db.execute(query)
        user_quest_data = result.all()

        # Calculate progress for each quest
        results = []
        for user_quest, quest in user_quest_data:
            # Get total objectives count
            objectives_total = len(quest.objectives)

            # Get approved objectives count
            if objectives_total > 0:
                objective_ids = [obj.id for obj in quest.objectives]
                approved_query = select(func.count(UserObjective.objective_id)).where(
                    UserObjective.user_id == user_uuid,
                    UserObjective.objective_id.in_(objective_ids),
                    UserObjective.status == "approved",
                )
                approved_result = await self.db.execute(approved_query)
                objectives_completed = approved_result.scalar_one()
            else:
                objectives_completed = 0

            results.append((user_quest, quest, objectives_completed, objectives_total))

        return results

    async def get_quest_objectives_with_progress(
        self, user_id: str, quest_id: UUID
    ) -> list[tuple[Objective, UserObjective | None]]:
        """
        Get quest objectives with user progress for a specific quest.

        Business Rules:
        - User must have accepted the quest (UserQuest record exists)
        - Returns all objectives for the quest with their progress
        - If UserObjective doesn't exist, progress will be None

        Args:
            user_id: User ID (UUID string)
            quest_id: Quest UUID

        Returns:
            List of tuples containing:
            - Objective record
            - UserObjective record (or None if not yet created)

        Raises:
            HTTPException: 404 if user hasn't accepted the quest
        """
        user_uuid = UUID(user_id)

        # Check if user has accepted this quest
        user_quest_query = select(UserQuest).where(
            UserQuest.user_id == user_uuid,
            UserQuest.quest_id == quest_id,
        )
        user_quest_result = await self.db.execute(user_quest_query)
        user_quest = user_quest_result.scalar_one_or_none()

        if user_quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest {quest_id} not found in user's accepted quests",
            )

        # Get all objectives for this quest, ordered by order field
        objectives_query = (
            select(Objective)
            .where(Objective.quest_id == quest_id)
            .order_by(Objective.order)
        )
        objectives_result = await self.db.execute(objectives_query)
        objectives = objectives_result.scalars().all()

        # Get all user objectives for these objectives in one query
        if objectives:
            objective_ids = [obj.id for obj in objectives]
            user_objectives_query = select(UserObjective).where(
                UserObjective.user_id == user_uuid,
                UserObjective.objective_id.in_(objective_ids),
            )
            user_objectives_result = await self.db.execute(user_objectives_query)
            user_objectives_list = user_objectives_result.scalars().all()

            # Create mapping for quick lookup
            user_objectives_map = {uo.objective_id: uo for uo in user_objectives_list}
        else:
            user_objectives_map = {}

        # Build result list with objectives and their progress
        results = []
        for objective in objectives:
            user_objective = user_objectives_map.get(objective.id)
            results.append((objective, user_objective))

        return results

    async def create_quest_with_objectives(
        self,
        user_id: str,
        title: str,
        description: str | None,
        points: int,
        difficulty: str,
        category_id: UUID,
        acceptance_deadline: datetime | None,
        completion_days: int | None,
        objectives_data: list[dict[str, object]],
    ) -> Quest:
        """
        Create a new quest with objectives in a single transaction.

        Business Rules:
        - User must have role='gm' (403 if not)
        - Category must exist (foreign key constraint)
        - Quest is created with status='draft'
        - All objectives are created atomically with the quest
        - Transaction ensures quest and objectives are created together or not at all

        Args:
            user_id: User ID (UUID string) - must be GM
            title: Quest title
            description: Quest description (optional)
            points: Points awarded for completion
            difficulty: Quest difficulty (easy|medium|hard)
            category_id: Category UUID (must exist)
            acceptance_deadline: Deadline to accept quest (optional)
            completion_days: Days allowed for completion (optional)
            objectives_data: List of objective data dictionaries

        Returns:
            Created Quest with related category and objectives loaded

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if category not found,
                          422 if validation fails
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Verify category exists before creating quest
        from app.db.models.category import Category

        category_query = select(Category).where(Category.id == category_id)
        category_result = await self.db.execute(category_query)
        category = category_result.scalar_one_or_none()

        if category is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Category with id {category_id} not found",
            )

        # Create quest with status='draft'
        quest = Quest(
            title=title,
            description=description,
            points=points,
            difficulty=difficulty,
            status="draft",
            category_id=category_id,
            acceptance_deadline=acceptance_deadline,
            completion_days=completion_days,
        )
        self.db.add(quest)
        await self.db.flush()  # Get quest.id before creating objectives

        # Create objectives with quest_id foreign key
        for obj_data in objectives_data:
            objective = Objective(
                quest_id=quest.id,
                title=obj_data["title"],
                description=obj_data.get("description"),
                evidence_required=obj_data.get("evidence_required", True),
                evidence_type=obj_data.get("evidence_type", "text"),
                depends_on_id=obj_data.get("depends_on_id"),
                order=obj_data.get("order", 0),
            )
            self.db.add(objective)

        # Commit transaction (creates quest and all objectives atomically)
        await self.db.commit()

        # Reload quest with relationships for response
        quest_query = (
            select(Quest)
            .where(Quest.id == quest.id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        quest_result = await self.db.execute(quest_query)
        created_quest = quest_result.scalar_one()

        return created_quest

    async def submit_objective_evidence(
        self, user_id: str, objective_id: UUID, evidence: str
    ) -> UserObjective:
        """
        Submit evidence for an objective.

        Business Rules:
        - User must have accepted the parent quest (UserQuest record exists)
        - Objective must be unlocked (no dependency or dependency is approved)
        - Evidence must not be empty if evidence is required

        Creates/Updates:
        - UserObjective record with status='submitted', evidence=evidence, submitted_at=now()
        - Notification for all GMs with type='evidence_submitted'

        Args:
            user_id: User ID (UUID string)
            objective_id: Objective UUID
            evidence: Evidence text submitted by user

        Returns:
            Updated UserObjective record

        Raises:
            HTTPException: 404 if objective not found or quest not accepted,
                          400 if objective is locked (dependencies not met),
                          422 if evidence validation fails
        """
        user_uuid = UUID(user_id)

        # Load objective with quest relationship
        objective_query = (
            select(Objective)
            .where(Objective.id == objective_id)
            .options(selectinload(Objective.quest))
        )
        objective_result = await self.db.execute(objective_query)
        objective = objective_result.scalar_one_or_none()

        if objective is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Objective with id {objective_id} not found",
            )

        # Check if user has accepted the parent quest
        user_quest_query = select(UserQuest).where(
            UserQuest.user_id == user_uuid,
            UserQuest.quest_id == objective.quest_id,
        )
        user_quest_result = await self.db.execute(user_quest_query)
        user_quest = user_quest_result.scalar_one_or_none()

        if user_quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="You must accept the quest before submitting evidence for its objectives",
            )

        # Validate evidence if required
        if objective.evidence_required and not evidence.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Evidence is required for this objective",
            )

        # Check if objective is unlocked (validate dependency chain)
        objective_service = ObjectiveService(self.db)
        is_unlocked = await objective_service.check_objective_unlocked(
            user_uuid, objective_id
        )
        if not is_unlocked:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This objective is locked. Complete the required dependencies first.",
            )

        # Check if UserObjective exists, if not create it
        user_objective_query = select(UserObjective).where(
            UserObjective.user_id == user_uuid,
            UserObjective.objective_id == objective_id,
        )
        user_objective_result = await self.db.execute(user_objective_query)
        user_objective = user_objective_result.scalar_one_or_none()

        submitted_at = datetime.now(UTC)

        if user_objective is None:
            # Create new UserObjective
            user_objective = UserObjective(
                user_id=user_uuid,
                objective_id=objective_id,
                status="submitted",
                evidence=evidence,
                submitted_at=submitted_at,
            )
            self.db.add(user_objective)
        else:
            # Update existing UserObjective
            user_objective.status = "submitted"
            user_objective.evidence = evidence
            user_objective.submitted_at = submitted_at

        # Create notifications for all GMs
        gm_users_query = select(User).where(User.role == "gm")
        gm_users_result = await self.db.execute(gm_users_query)
        gm_users = gm_users_result.scalars().all()

        for gm_user in gm_users:
            notification = Notification(
                user_id=gm_user.id,
                type="evidence_submitted",
                message=f"Evidence submitted for objective: {objective.title}",
                reference_id=objective_id,
            )
            self.db.add(notification)

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(user_objective)

        return user_objective

    async def update_quest(
        self,
        user_id: str,
        quest_id: UUID,
        title: str | None = None,
        description: str | None = None,
        points: int | None = None,
        difficulty: str | None = None,
        category_id: UUID | None = None,
        acceptance_deadline: datetime | None = None,
        completion_days: int | None = None,
    ) -> Quest:
        """
        Update a quest (GM only, draft quests only).

        Business Rules:
        - User must have role='gm' (403 if not)
        - Quest must exist (404 if not)
        - Quest must have status='draft' (400 if not)
        - Category must exist if category_id is provided (422 if not)
        - Only updates fields that are provided (partial update)

        Args:
            user_id: User ID (UUID string) - must be GM
            quest_id: Quest UUID
            title: New quest title (optional)
            description: New quest description (optional)
            points: New points value (optional)
            difficulty: New difficulty (optional)
            category_id: New category UUID (optional)
            acceptance_deadline: New acceptance deadline (optional)
            completion_days: New completion days (optional)

        Returns:
            Updated Quest with related category and objectives loaded

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if quest not found,
                          400 if quest is published/archived,
                          422 if category not found
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Load quest
        query = (
            select(Quest)
            .where(Quest.id == quest_id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        result = await self.db.execute(query)
        quest = result.scalar_one_or_none()

        if quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest with id {quest_id} not found",
            )

        # Check quest status - only allow editing draft quests
        if quest.status != "draft":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot edit a {quest.status} quest. Only draft quests can be edited.",
            )

        # Verify category exists if category_id is provided
        if category_id is not None:
            from app.db.models.category import Category

            category_query = select(Category).where(Category.id == category_id)
            category_result = await self.db.execute(category_query)
            category = category_result.scalar_one_or_none()

            if category is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Category with id {category_id} not found",
                )

        # Update fields (only if provided)
        if title is not None:
            quest.title = title
        if description is not None:
            quest.description = description
        if points is not None:
            quest.points = points
        if difficulty is not None:
            quest.difficulty = difficulty
        if category_id is not None:
            quest.category_id = category_id
            # Assign the fetched Category object to ensure fresh data
            quest.category = category
        if acceptance_deadline is not None:
            quest.acceptance_deadline = acceptance_deadline
        if completion_days is not None:
            quest.completion_days = completion_days

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(quest)

        return quest

    async def publish_quest(self, user_id: str, quest_id: UUID) -> Quest:
        """
        Publish a quest (draft -> published).

        Business Rules:
        - User must have role='gm' (403 if not)
        - Quest must exist (404 if not)
        - Quest must have status='draft' (400 if not)
        - Sets status='published', making quest visible to users

        Args:
            user_id: User ID (UUID string) - must be GM
            quest_id: Quest UUID

        Returns:
            Updated Quest with status='published'

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if quest not found,
                          400 if quest is not draft
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Load quest
        query = (
            select(Quest)
            .where(Quest.id == quest_id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        result = await self.db.execute(query)
        quest = result.scalar_one_or_none()

        if quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest with id {quest_id} not found",
            )

        # Check quest status - only allow publishing draft quests
        if quest.status != "draft":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot publish a {quest.status} quest. Only draft quests can be published.",
            )

        # Update status to published
        quest.status = "published"

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(quest)

        return quest

    async def archive_quest(self, user_id: str, quest_id: UUID) -> Quest:
        """
        Archive a quest.

        Business Rules:
        - User must have role='gm' (403 if not)
        - Quest must exist (404 if not)
        - Cannot archive quest with active UserQuests (status='accepted') - returns 400

        Args:
            user_id: User ID (UUID string) - must be GM
            quest_id: Quest UUID

        Returns:
            Updated Quest with status='archived'

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if quest not found,
                          400 if quest has active UserQuests
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Load quest
        query = (
            select(Quest)
            .where(Quest.id == quest_id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        result = await self.db.execute(query)
        quest = result.scalar_one_or_none()

        if quest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Quest with id {quest_id} not found",
            )

        # Check for active UserQuests (status='accepted')
        active_user_quests_query = select(func.count(UserQuest.user_id)).where(
            UserQuest.quest_id == quest_id,
            UserQuest.status == "accepted",
        )
        active_count_result = await self.db.execute(active_user_quests_query)
        active_count = active_count_result.scalar_one()

        if active_count > 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot archive quest with {active_count} active user(s). Users must complete or abandon the quest first.",
            )

        # Update status to archived
        quest.status = "archived"

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(quest)

        return quest

    async def get_evidence_queue(
        self,
        user_id: str,
        quest_filter: UUID | None = None,
        user_filter: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict[str, object]], int]:
        """
        Get evidence submissions awaiting review (GM only).

        Business Rules:
        - User must have role='gm' (403 if not)
        - Returns all UserObjective records with status='submitted'
        - Includes user details, quest title, objective title
        - Sorted by submitted_at ascending (FIFO - oldest first)
        - Supports filtering by quest_id and/or user_id
        - Supports pagination with limit/offset

        Args:
            user_id: GM user ID (UUID string)
            quest_filter: Optional quest UUID to filter by
            user_filter: Optional user UUID to filter by
            limit: Number of items per page (max 100)
            offset: Number of items to skip

        Returns:
            Tuple of (evidence_items_list, total_count)

        Raises:
            HTTPException: 403 if user is not GM
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Build base query for submitted evidence
        # Join UserObjective -> Objective -> Quest -> User
        query = (
            select(
                UserObjective,
                Objective.title.label("objective_title"),
                Quest.id.label("quest_id"),
                Quest.title.label("quest_title"),
                User.id.label("submitter_id"),
                User.display_name.label("submitter_display_name"),
                User.email.label("submitter_email"),
            )
            .join(Objective, UserObjective.objective_id == Objective.id)
            .join(Quest, Objective.quest_id == Quest.id)
            .join(User, UserObjective.user_id == User.id)
            .where(UserObjective.status == "submitted")
        )

        # Apply filters
        if quest_filter is not None:
            query = query.where(Quest.id == quest_filter)

        if user_filter is not None:
            query = query.where(UserObjective.user_id == user_filter)

        # Get total count matching filters
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        # Apply sorting and pagination
        query = (
            query.order_by(UserObjective.submitted_at.asc()).limit(limit).offset(offset)
        )

        # Execute query
        result = await self.db.execute(query)
        rows = result.all()

        # Build response items
        items = []
        for row in rows:
            user_objective = row[0]
            item = {
                "user_id": user_objective.user_id,
                "objective_id": user_objective.objective_id,
                "quest_id": row.quest_id,
                "quest_title": row.quest_title,
                "objective_title": row.objective_title,
                "evidence": user_objective.evidence,
                "submitted_at": user_objective.submitted_at,
                "user": {
                    "id": row.submitter_id,
                    "display_name": row.submitter_display_name,
                    "email": row.submitter_email,
                },
            }
            items.append(item)

        return items, total

    async def approve_evidence(
        self, user_id: str, user_obj_user_id: UUID, objective_id: UUID
    ) -> tuple[UserObjective, list[UUID]]:
        """
        Approve submitted evidence (GM only).

        Business Rules:
        - User must have role='gm' (403 if not)
        - UserObjective must exist (404 if not)
        - UserObjective must have status='submitted' (400 if not)
        - Sets status='approved', reviewed_at=now()
        - Creates notification for user with type='evidence_approved'
        - Checks and unlocks dependent objectives

        Args:
            user_id: GM user ID (UUID string)
            user_obj_user_id: User ID from UserObjective composite key
            objective_id: Objective ID from UserObjective composite key

        Returns:
            Tuple of (updated UserObjective, list of unlocked objective IDs)

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if UserObjective not found,
                          400 if evidence not in submitted state
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Load UserObjective with objective relationship
        user_objective_query = (
            select(UserObjective)
            .where(
                UserObjective.user_id == user_obj_user_id,
                UserObjective.objective_id == objective_id,
            )
            .options(selectinload(UserObjective.objective))
        )
        user_objective_result = await self.db.execute(user_objective_query)
        user_objective = user_objective_result.scalar_one_or_none()

        if user_objective is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evidence submission not found for user {user_obj_user_id} and objective {objective_id}",
            )

        # Validate status is 'submitted'
        if user_objective.status != "submitted":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Evidence is not in submitted state (current status: {user_objective.status})",
            )

        # Update status to approved and set reviewer
        user_objective.status = "approved"
        user_objective.reviewed_at = datetime.now(UTC)
        user_objective.reviewer_id = user_uuid

        # Create notification for user
        notification = Notification(
            user_id=user_obj_user_id,
            type="evidence_approved",
            message=f"Your evidence for '{user_objective.objective.title}' has been approved!",
            reference_id=objective_id,
        )
        self.db.add(notification)

        # Find dependent objectives to unlock
        unlocked_objective_ids: list[UUID] = []

        # Query for objectives that depend on the approved objective
        dependent_objectives_query = select(Objective).where(
            Objective.depends_on_id == objective_id,
            Objective.quest_id == user_objective.objective.quest_id,
        )
        dependent_objectives_result = await self.db.execute(dependent_objectives_query)
        dependent_objectives = dependent_objectives_result.scalars().all()

        # Check and unlock dependent objectives using ObjectiveService
        objective_service = ObjectiveService(self.db)
        for dependent_obj in dependent_objectives:
            is_unlocked = await objective_service.check_objective_unlocked(
                user_obj_user_id, dependent_obj.id
            )
            if is_unlocked:
                unlocked_objective_ids.append(dependent_obj.id)

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(user_objective)

        return user_objective, unlocked_objective_ids

    async def reject_evidence(
        self, user_id: str, user_obj_user_id: UUID, objective_id: UUID, feedback: str
    ) -> UserObjective:
        """
        Reject submitted evidence with feedback (GM only).

        Business Rules:
        - User must have role='gm' (403 if not)
        - UserObjective must exist (404 if not)
        - UserObjective must have status='submitted' (400 if not)
        - Feedback must be provided (400 if empty)
        - Sets status='rejected', reviewed_at=now(), stores feedback
        - Creates notification for user with type='evidence_rejected'
        - Allows resubmission (user can submit again)

        Args:
            user_id: GM user ID (UUID string)
            user_obj_user_id: User ID from UserObjective composite key
            objective_id: Objective ID from UserObjective composite key
            feedback: Feedback explaining why evidence was rejected

        Returns:
            Updated UserObjective with rejection details

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if UserObjective not found,
                          400 if evidence not in submitted state or feedback empty
        """
        user_uuid = UUID(user_id)

        # Note: GM role check is done at endpoint level via require_gm dependency
        # Validate feedback is provided
        if not feedback or not feedback.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Feedback is required when rejecting evidence",
            )

        # Load UserObjective with objective relationship
        user_objective_query = (
            select(UserObjective)
            .where(
                UserObjective.user_id == user_obj_user_id,
                UserObjective.objective_id == objective_id,
            )
            .options(selectinload(UserObjective.objective))
        )
        user_objective_result = await self.db.execute(user_objective_query)
        user_objective = user_objective_result.scalar_one_or_none()

        if user_objective is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Evidence submission not found for user {user_obj_user_id} and objective {objective_id}",
            )

        # Validate status is 'submitted'
        if user_objective.status != "submitted":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Evidence is not in submitted state (current status: {user_objective.status})",
            )

        # Update status to rejected with feedback and set reviewer
        user_objective.status = "rejected"
        user_objective.reviewed_at = datetime.now(UTC)
        user_objective.feedback = feedback
        user_objective.reviewer_id = user_uuid

        # Create notification for user with feedback
        notification = Notification(
            user_id=user_obj_user_id,
            type="evidence_rejected",
            message=f"Your evidence for '{user_objective.objective.title}' was rejected. Feedback: {feedback}",
            reference_id=objective_id,
        )
        self.db.add(notification)

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(user_objective)

        return user_objective

    async def extend_quest_deadline(
        self, gm_user_id: str, user_quest_id: UUID, additional_days: int
    ) -> tuple[UserQuest, Quest]:
        """
        Extend deadline for a user's quest (GM only).

        Business Rules:
        - User must have role='gm' (403 if not)
        - UserQuest must exist (404 if not)
        - UserQuest must have status='accepted' (400 if not)
        - additional_days must be positive (validated by Pydantic schema)
        - Updates deadline by adding additional_days to current deadline
        - Creates notification for user with type='extension_granted'

        Args:
            gm_user_id: GM user ID (UUID string)
            user_quest_id: UserQuest ID
            additional_days: Number of days to add to deadline

        Returns:
            Tuple of (Updated UserQuest with new deadline, Quest with
            relationships)

        Raises:
            HTTPException: 403 if user is not GM,
                          404 if UserQuest not found,
                          400 if quest not in accepted state
        """
        gm_uuid = UUID(gm_user_id)

        # Verify user is GM
        user_query = select(User).where(User.id == gm_uuid)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if user is None or user.role != "gm":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only GM users can extend quest deadlines",
            )

        # Load UserQuest with Quest joined
        user_quest_query = (
            select(UserQuest, Quest)
            .join(Quest, UserQuest.quest_id == Quest.id)
            .where(UserQuest.id == user_quest_id)
            .options(
                selectinload(Quest.category),
                selectinload(Quest.objectives),
            )
        )
        result = await self.db.execute(user_quest_query)
        row = result.one_or_none()

        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"UserQuest not found with id {user_quest_id}",
            )

        user_quest, quest = row

        # Validate status is 'accepted'
        if user_quest.status != "accepted":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Quest is not in accepted state "
                    f"(current status: {user_quest.status})"
                ),
            )

        # Calculate new deadline
        if user_quest.deadline is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quest has no deadline to extend",
            )

        new_deadline = user_quest.deadline + timedelta(days=additional_days)
        user_quest.deadline = new_deadline

        # Create notification for user
        deadline_str = new_deadline.strftime("%Y-%m-%d %H:%M:%S %Z")
        notification = Notification(
            user_id=user_quest.user_id,
            type="extension_granted",
            message=(
                f"Your deadline for '{quest.title}' has been extended by "
                f"{additional_days} day(s). New deadline: {deadline_str}"
            ),
            reference_id=user_quest.quest_id,
        )
        self.db.add(notification)

        # Commit transaction
        await self.db.commit()
        await self.db.refresh(user_quest)
        await self.db.refresh(quest)

        return user_quest, quest
