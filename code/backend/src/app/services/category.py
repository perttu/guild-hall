"""Category and Chapter service layer."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.category import Category
from app.db.models.chapter import Chapter


class CategoryService:
    """Service for category management."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def create_category(
        self,
        name: str,
        icon: str | None = None,
        description: str | None = None,
    ) -> Category:
        """
        Create a new category.

        Args:
            name: Category name (must be unique)
            icon: Optional icon identifier
            description: Optional description

        Returns:
            Created category

        Raises:
            HTTPException 400: Category with this name already exists
        """
        # Check if category with this name already exists
        stmt = select(Category).where(func.lower(Category.name) == name.lower())
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category with name '{name}' already exists",
            )

        # Create new category
        category = Category(
            name=name,
            icon=icon,
            description=description,
        )
        self.db.add(category)
        await self.db.flush()
        await self.db.refresh(category)

        return category

    async def update_category(
        self,
        category_id: UUID,
        name: str | None = None,
        icon: str | None = None,
        description: str | None = None,
    ) -> Category:
        """
        Update a category (partial update).

        Args:
            category_id: Category UUID
            name: Optional new name (must be unique)
            icon: Optional new icon
            description: Optional new description

        Returns:
            Updated category

        Raises:
            HTTPException 404: Category not found
            HTTPException 400: Name already exists for another category
        """
        # Get existing category
        stmt = select(Category).where(Category.id == category_id)
        result = await self.db.execute(stmt)
        category = result.scalar_one_or_none()

        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )

        # Check for name uniqueness if name is being updated
        if name is not None and name != category.name:
            stmt = select(Category).where(func.lower(Category.name) == name.lower())
            result = await self.db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Category with name '{name}' already exists",
                )

            category.name = name

        # Update other fields if provided
        if icon is not None:
            category.icon = icon
        if description is not None:
            category.description = description

        await self.db.flush()
        await self.db.refresh(category)

        return category

    async def delete_category(self, category_id: UUID) -> None:
        """
        Delete a category if it has no associated quests.

        Args:
            category_id: Category UUID

        Raises:
            HTTPException 404: Category not found
            HTTPException 400: Category has associated quests (cannot delete)
        """
        # Get category with quests relationship loaded
        stmt = (
            select(Category)
            .where(Category.id == category_id)
            .options(selectinload(Category.quests))
        )
        result = await self.db.execute(stmt)
        category = result.scalar_one_or_none()

        if not category:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )

        # Check if category has associated quests
        if category.quests:
            quest_count = len(category.quests)
            quest_word = "quests" if quest_count > 1 else "quest"
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Cannot delete category with {quest_count} associated {quest_word}"
                ),
            )

        # Delete category
        await self.db.delete(category)
        await self.db.flush()


class ChapterService:
    """Service for chapter management."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def create_chapter(
        self,
        name: str,
        icon: str | None = None,
        description: str | None = None,
    ) -> Chapter:
        """
        Create a new chapter.

        Args:
            name: Chapter name (must be unique)
            icon: Optional icon identifier
            description: Optional description

        Returns:
            Created chapter

        Raises:
            HTTPException 400: Chapter with this name already exists
        """
        # Check if chapter with this name already exists
        stmt = select(Chapter).where(func.lower(Chapter.name) == name.lower())
        result = await self.db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Chapter with name '{name}' already exists",
            )

        # Create new chapter
        chapter = Chapter(
            name=name,
            icon=icon,
            description=description,
        )
        self.db.add(chapter)
        await self.db.flush()
        await self.db.refresh(chapter)

        return chapter

    async def update_chapter(
        self,
        chapter_id: UUID,
        name: str | None = None,
        icon: str | None = None,
        description: str | None = None,
    ) -> Chapter:
        """
        Update a chapter (partial update).

        Args:
            chapter_id: Chapter UUID
            name: Optional new name (must be unique)
            icon: Optional new icon
            description: Optional new description

        Returns:
            Updated chapter

        Raises:
            HTTPException 404: Chapter not found
            HTTPException 400: Name already exists for another chapter
        """
        # Get existing chapter
        stmt = select(Chapter).where(Chapter.id == chapter_id)
        result = await self.db.execute(stmt)
        chapter = result.scalar_one_or_none()

        if not chapter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found",
            )

        # Check for name uniqueness if name is being updated
        if name is not None and name != chapter.name:
            stmt = select(Chapter).where(func.lower(Chapter.name) == name.lower())
            result = await self.db.execute(stmt)
            existing = result.scalar_one_or_none()

            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Chapter with name '{name}' already exists",
                )

            chapter.name = name

        # Update other fields if provided
        if icon is not None:
            chapter.icon = icon
        if description is not None:
            chapter.description = description

        await self.db.flush()
        await self.db.refresh(chapter)

        return chapter

    async def delete_chapter(self, chapter_id: UUID) -> None:
        """
        Delete a chapter.

        Note: Currently chapters have no relationships to other entities.
        When multi-tenancy is implemented, this will need to check for
        associated users/quests/etc.

        Args:
            chapter_id: Chapter UUID

        Raises:
            HTTPException 404: Chapter not found
        """
        # Get chapter
        stmt = select(Chapter).where(Chapter.id == chapter_id)
        result = await self.db.execute(stmt)
        chapter = result.scalar_one_or_none()

        if not chapter:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chapter not found",
            )

        # Delete chapter
        await self.db.delete(chapter)
        await self.db.flush()
