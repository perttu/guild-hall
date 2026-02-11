"""Quest Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AcceptQuestRequest(BaseModel):
    """Request schema for accepting a quest."""

    exclusive_code: str | None = Field(
        None, description="Code required for exclusive quests"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class CategoryResponse(BaseModel):
    """Category response schema for quest listings."""

    id: UUID = Field(..., description="Category UUID")
    name: str = Field(..., description="Category name")
    icon: str | None = Field(None, description="Category icon")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestResponse(BaseModel):
    """Quest response schema for listings."""

    id: UUID = Field(..., description="Quest UUID")
    title: str = Field(..., description="Quest title")
    description: str | None = Field(None, description="Quest description")
    points: int = Field(..., description="Points awarded for completion")
    difficulty: str = Field(..., description="Quest difficulty (easy|medium|hard)")
    category: CategoryResponse | None = Field(None, description="Quest category")
    objectives_count: int = Field(..., description="Number of objectives")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(None, description="Days allowed for completion")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestListResponse(BaseModel):
    """Paginated quest list response."""

    items: list[QuestResponse] = Field(..., description="List of quests")
    total: int = Field(..., description="Total number of quests matching filters")
    limit: int = Field(..., description="Number of items per page")
    offset: int = Field(..., description="Number of items skipped")


class ObjectiveResponse(BaseModel):
    """Objective response schema for quest details."""

    id: UUID = Field(..., description="Objective UUID")
    title: str = Field(..., description="Objective title")
    description: str | None = Field(None, description="Objective description")
    evidence_required: bool = Field(..., description="Whether evidence is required")
    evidence_type: str = Field(
        ..., description="Type of evidence (none|text|link|text_or_link)"
    )
    depends_on_id: UUID | None = Field(
        None, description="ID of objective this depends on"
    )
    order: int = Field(..., description="Display order")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestDetailResponse(BaseModel):
    """Quest detail response with full objectives and category."""

    id: UUID = Field(..., description="Quest UUID")
    title: str = Field(..., description="Quest title")
    description: str | None = Field(None, description="Quest description")
    points: int = Field(..., description="Points awarded for completion")
    difficulty: str = Field(..., description="Quest difficulty (easy|medium|hard)")
    status: str = Field(..., description="Quest status (draft|published|archived)")
    category: CategoryResponse | None = Field(None, description="Quest category")
    objectives: list[ObjectiveResponse] = Field(..., description="List of objectives")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(None, description="Days allowed for completion")

    class Config:
        """Pydantic config."""

        from_attributes = True


class UserQuestResponse(BaseModel):
    """UserQuest response schema for quest acceptance."""

    id: UUID = Field(..., description="UserQuest ID (database primary key)")
    user_id: UUID = Field(..., description="User UUID")
    quest_id: UUID = Field(..., description="Quest UUID")
    status: str = Field(
        ...,
        description="UserQuest status (accepted|in_progress|completed|abandoned)",
    )
    accepted_at: datetime = Field(..., description="Timestamp when quest was accepted")
    deadline: datetime = Field(..., description="Calculated completion deadline")
    extended_deadline: datetime | None = Field(
        None, description="Extended deadline if granted"
    )
    extension_requested: bool = Field(
        False, description="Whether extension has been requested"
    )
    extension_granted: bool | None = Field(
        None, description="Whether extension was granted (null=pending)"
    )
    quest: QuestDetailResponse = Field(..., description="Full quest details")

    class Config:
        """Pydantic config."""

        from_attributes = True


class MyQuestResponse(BaseModel):
    """Response schema for user's accepted quests with progress tracking."""

    id: UUID = Field(..., description="UserQuest ID (database primary key)")
    user_id: UUID = Field(..., description="User UUID")
    quest_id: UUID = Field(..., description="Quest UUID")
    status: str = Field(
        ...,
        description="UserQuest status (accepted|in_progress|completed|abandoned)",
    )
    accepted_at: datetime = Field(..., description="Timestamp when quest was accepted")
    deadline: datetime | None = Field(
        None, description="Calculated completion deadline"
    )
    extended_deadline: datetime | None = Field(
        None, description="Extended deadline if granted"
    )
    extension_requested: bool = Field(
        False, description="Whether extension has been requested"
    )
    extension_granted: bool | None = Field(
        None, description="Whether extension was granted (null=pending)"
    )
    quest: QuestDetailResponse = Field(..., description="Full quest details")
    objectives_completed: int = Field(..., description="Number of approved objectives")
    objectives_total: int = Field(..., description="Total number of objectives")
    completion_percentage: int = Field(
        ..., description="Completion percentage (0-100)", ge=0, le=100
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class ObjectiveProgressResponse(BaseModel):
    """Response schema combining Objective data with UserObjective progress."""

    # Objective fields
    id: UUID = Field(..., description="Objective UUID")
    title: str = Field(..., description="Objective title")
    description: str | None = Field(None, description="Objective description")
    evidence_required: bool = Field(..., description="Whether evidence is required")
    evidence_type: str = Field(
        ..., description="Type of evidence (none|text|link|text_or_link)"
    )
    depends_on_id: UUID | None = Field(
        None, description="ID of objective this depends on"
    )
    order: int = Field(..., description="Display order")

    # UserObjective progress fields
    status: str = Field(
        ...,
        description="User objective status (locked|available|submitted|approved|rejected)",
    )
    evidence: str | None = Field(None, description="Evidence submitted by user")
    submitted_at: datetime | None = Field(
        None, description="Timestamp when evidence was submitted"
    )
    reviewed_at: datetime | None = Field(
        None, description="Timestamp when evidence was reviewed"
    )
    feedback: str | None = Field(None, description="Feedback from reviewer")

    # Calculated field
    is_unlocked: bool = Field(
        ...,
        description="Whether objective is unlocked (no dependency or dependency completed)",
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class SubmitEvidenceRequest(BaseModel):
    """Request schema for submitting evidence for an objective."""

    evidence: str = Field(
        ..., description="Evidence text submitted by user", min_length=1
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class UserObjectiveResponse(BaseModel):
    """Response schema for UserObjective."""

    user_id: UUID = Field(..., description="User UUID")
    objective_id: UUID = Field(..., description="Objective UUID")
    status: str = Field(
        ...,
        description="User objective status (locked|available|submitted|approved|rejected)",
    )
    evidence: str | None = Field(None, description="Evidence submitted by user")
    submitted_at: datetime | None = Field(
        None, description="Timestamp when evidence was submitted"
    )
    reviewed_at: datetime | None = Field(
        None, description="Timestamp when evidence was reviewed"
    )
    feedback: str | None = Field(None, description="Feedback from reviewer")
    reviewer_id: UUID | None = Field(
        None, description="UUID of the GM who reviewed the evidence"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class AchievementResponse(BaseModel):
    """Response schema for Achievement."""

    id: UUID = Field(..., description="Achievement UUID")
    name: str = Field(..., description="Achievement name")
    description: str | None = Field(None, description="Achievement description")
    badge_id: str | None = Field(None, description="Badge icon identifier")
    rarity: str = Field(..., description="Achievement rarity level")
    points: int = Field(..., description="Points awarded for achievement")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestCompletionResponse(BaseModel):
    """Response schema for quest completion endpoint."""

    user_quest: UserQuestResponse = Field(..., description="Completed UserQuest record")
    points_earned: int = Field(..., description="Points awarded for quest completion")
    achievements_unlocked: list[AchievementResponse] = Field(
        ..., description="Achievements unlocked by completing this quest"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class UserAchievementResponse(BaseModel):
    """Response schema for user's unlocked achievements."""

    id: UUID = Field(..., description="Achievement UUID")
    name: str = Field(..., description="Achievement name")
    description: str | None = Field(None, description="Achievement description")
    badge_id: str | None = Field(None, description="Badge icon identifier")
    rarity: str = Field(..., description="Achievement rarity level")
    unlocked_at: datetime = Field(
        ..., description="Timestamp when achievement was unlocked"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class LeaderboardEntryResponse(BaseModel):
    """Response schema for leaderboard entry."""

    rank: int = Field(
        ..., description="User rank on leaderboard (1-based, handles ties)"
    )
    user_id: UUID = Field(..., description="User UUID")
    display_name: str | None = Field(None, description="User display name")
    avatar_url: str | None = Field(None, description="User avatar URL")
    points: int = Field(..., description="Total points earned")
    quests_completed: int = Field(..., description="Number of quests completed")
    achievements_count: int = Field(..., description="Number of achievements unlocked")

    class Config:
        """Pydantic config."""

        from_attributes = True


class LeaderboardResponse(BaseModel):
    """Response schema for leaderboard with optional current user rank."""

    entries: list[LeaderboardEntryResponse] = Field(
        ..., description="Leaderboard entries"
    )
    current_user_rank: int | None = Field(
        None, description="Current user's rank (only if authenticated)"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class ObjectiveCreateRequest(BaseModel):
    """Request schema for creating an objective within a quest."""

    title: str = Field(..., description="Objective title", min_length=1)
    description: str | None = Field(None, description="Objective description")
    evidence_required: bool = Field(
        True, description="Whether evidence is required for this objective"
    )
    evidence_type: str = Field(
        "text",
        description="Type of evidence required (none|text|link|text_or_link)",
        pattern="^(none|text|link|text_or_link)$",
    )
    depends_on_id: UUID | None = Field(
        None, description="ID of objective this depends on"
    )
    order: int = Field(0, description="Display order", ge=0)

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestCreateRequest(BaseModel):
    """Request schema for GM users to create a new quest."""

    title: str = Field(..., description="Quest title", min_length=1, max_length=255)
    description: str | None = Field(None, description="Quest description")
    points: int = Field(..., description="Points awarded for completion", ge=0)
    difficulty: str = Field(
        ...,
        description="Quest difficulty level",
        pattern="^(easy|medium|hard)$",
    )
    category_id: UUID = Field(..., description="Category UUID")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(
        None, description="Days allowed for completion", ge=1
    )
    objectives: list[ObjectiveCreateRequest] = Field(
        ..., description="List of objectives for this quest", min_length=1
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestCreateResponse(BaseModel):
    """Response schema for GM quest creation endpoint."""

    id: UUID = Field(..., description="Quest UUID")
    title: str = Field(..., description="Quest title")
    description: str | None = Field(None, description="Quest description")
    points: int = Field(..., description="Points awarded for completion")
    difficulty: str = Field(..., description="Quest difficulty (easy|medium|hard)")
    status: str = Field(..., description="Quest status (should be 'draft')")
    category: CategoryResponse | None = Field(None, description="Quest category")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(None, description="Days allowed for completion")
    objectives: list[ObjectiveResponse] = Field(..., description="Created objectives")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestUpdateRequest(BaseModel):
    """Request schema for GM users to update a quest."""

    title: str | None = Field(
        None, description="Quest title", min_length=1, max_length=255
    )
    description: str | None = Field(None, description="Quest description")
    points: int | None = Field(None, description="Points awarded for completion", ge=0)
    difficulty: str | None = Field(
        None,
        description="Quest difficulty level",
        pattern="^(easy|medium|hard)$",
    )
    category_id: UUID | None = Field(None, description="Category UUID")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(
        None, description="Days allowed for completion", ge=1
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class EvidenceSubmitterResponse(BaseModel):
    """Response schema for user who submitted evidence."""

    id: UUID = Field(..., description="User UUID")
    display_name: str | None = Field(None, description="User display name")
    email: str = Field(..., description="User email")

    class Config:
        """Pydantic config."""

        from_attributes = True


class EvidenceQueueItemResponse(BaseModel):
    """Response schema for a single item in the GM evidence review queue."""

    user_id: UUID = Field(..., description="User UUID")
    objective_id: UUID = Field(..., description="Objective UUID")
    quest_id: UUID = Field(..., description="Quest UUID")
    quest_title: str = Field(..., description="Quest title")
    objective_title: str = Field(..., description="Objective title")
    evidence: str = Field(..., description="Evidence text submitted by user")
    submitted_at: datetime = Field(
        ..., description="Timestamp when evidence was submitted"
    )
    user: EvidenceSubmitterResponse = Field(
        ..., description="User who submitted evidence"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class EvidenceQueueResponse(BaseModel):
    """Response schema for paginated evidence review queue."""

    items: list[EvidenceQueueItemResponse] = Field(
        ..., description="List of evidence submissions awaiting review"
    )
    total: int = Field(
        ..., description="Total number of evidence submissions matching filters"
    )
    limit: int = Field(..., description="Number of items per page")
    offset: int = Field(..., description="Number of items skipped")

    class Config:
        """Pydantic config."""

        from_attributes = True


class RejectEvidenceRequest(BaseModel):
    """Request schema for rejecting evidence submission."""

    feedback: str = Field(
        ..., description="Feedback explaining why evidence was rejected", min_length=1
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class EvidenceReviewResponse(BaseModel):
    """Response schema for evidence approval/rejection."""

    user_objective: UserObjectiveResponse = Field(
        ..., description="Updated UserObjective with review status"
    )
    unlocked_objectives: list[UUID] = Field(
        default_factory=list,
        description="List of objective IDs that were unlocked (for approval only)",
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class ExtendQuestRequest(BaseModel):
    """Request schema for extending quest deadline."""

    additional_days: int = Field(
        ..., description="Number of additional days to add to deadline", gt=0
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class ExtendQuestResponse(BaseModel):
    """Response schema for quest deadline extension."""

    user_id: UUID = Field(..., description="User UUID")
    quest_id: UUID = Field(..., description="Quest UUID")
    status: str = Field(..., description="UserQuest status")
    accepted_at: datetime = Field(..., description="Timestamp when quest was accepted")
    deadline: datetime = Field(..., description="Updated completion deadline")
    quest: QuestDetailResponse = Field(..., description="Full quest details")

    class Config:
        """Pydantic config."""

        from_attributes = True
