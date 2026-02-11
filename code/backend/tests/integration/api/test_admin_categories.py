"""Integration tests for admin category and chapter management endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.category import Category
from app.db.models.chapter import Chapter
from app.db.models.quest import Quest


class TestCategoryManagement:
    """Test category CRUD operations (admin only)."""

    @pytest.mark.asyncio
    async def test_create_category_success(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test creating a new category as admin."""
        response = await client.post(
            "/api/v1/admin/categories",
            json={
                "name": "Combat Training",
                "icon": "sword",
                "description": "Quests related to combat skills",
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Combat Training"
        assert data["icon"] == "sword"
        assert data["description"] == "Quests related to combat skills"
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    @pytest.mark.asyncio
    async def test_create_category_unauthenticated(self, client: AsyncClient) -> None:
        """Test creating category without authentication."""
        response = await client.post(
            "/api/v1/admin/categories",
            json={"name": "Test Category"},
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_category_non_admin(
        self, client: AsyncClient, user_token: str
    ) -> None:
        """Test creating category as non-admin user."""
        response = await client.post(
            "/api/v1/admin/categories",
            json={"name": "Test Category"},
            headers={"Authorization": f"Bearer {user_token}"},
        )

        assert response.status_code == 403
        assert "admin role required" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_create_category_duplicate_name(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test creating category with duplicate name."""
        # Create first category
        category = Category(name="Unique Category", icon="star")
        db_session.add(category)
        await db_session.commit()

        # Try to create second category with same name (case-insensitive)
        response = await client.post(
            "/api/v1/admin/categories",
            json={"name": "unique category"},  # Different case
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_update_category_success(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test updating a category as admin."""
        # Create category
        category = Category(name="Original Name", icon="old", description="Old desc")
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)

        # Update category
        response = await client.put(
            f"/api/v1/admin/categories/{category.id}",
            json={
                "name": "Updated Name",
                "icon": "new",
                "description": "New description",
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"
        assert data["icon"] == "new"
        assert data["description"] == "New description"

    @pytest.mark.asyncio
    async def test_update_category_partial(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test partial update of category (only name)."""
        # Create category
        category = Category(name="Original", icon="star", description="Desc")
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)

        # Update only name
        response = await client.put(
            f"/api/v1/admin/categories/{category.id}",
            json={"name": "New Name"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "New Name"
        assert data["icon"] == "star"  # Unchanged
        assert data["description"] == "Desc"  # Unchanged

    @pytest.mark.asyncio
    async def test_update_category_not_found(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test updating non-existent category."""
        from uuid import uuid4

        fake_id = uuid4()

        response = await client.put(
            f"/api/v1/admin/categories/{fake_id}",
            json={"name": "New Name"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_category_duplicate_name(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test updating category to existing name."""
        # Create two categories
        cat1 = Category(name="Category One")
        cat2 = Category(name="Category Two")
        db_session.add_all([cat1, cat2])
        await db_session.commit()
        await db_session.refresh(cat2)

        # Try to rename cat2 to cat1's name
        response = await client.put(
            f"/api/v1/admin/categories/{cat2.id}",
            json={"name": "Category One"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_delete_category_success(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test deleting a category with no quests."""
        # Create category
        category = Category(name="Deletable Category")
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)

        # Delete category
        response = await client.delete(
            f"/api/v1/admin/categories/{category.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_delete_category_not_found(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test deleting non-existent category."""
        from uuid import uuid4

        fake_id = uuid4()

        response = await client.delete(
            f"/api/v1/admin/categories/{fake_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_category_with_quests_blocked(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test that deletion is blocked when category has associated quests."""
        # Create category
        category = Category(name="Category With Quests")
        db_session.add(category)
        await db_session.flush()

        # Create quest in this category
        quest = Quest(
            title="Test Quest",
            category_id=category.id,
            points=100,
            difficulty="easy",
            status="draft",
        )
        db_session.add(quest)
        await db_session.commit()
        await db_session.refresh(category)

        # Try to delete category
        response = await client.delete(
            f"/api/v1/admin/categories/{category.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        detail = response.json()["detail"].lower()
        assert "cannot delete" in detail
        assert "quest" in detail

    @pytest.mark.asyncio
    async def test_delete_category_non_admin(
        self, client: AsyncClient, user_token: str, db_session: AsyncSession
    ) -> None:
        """Test deleting category as non-admin."""
        category = Category(name="Test Category")
        db_session.add(category)
        await db_session.commit()
        await db_session.refresh(category)

        response = await client.delete(
            f"/api/v1/admin/categories/{category.id}",
            headers={"Authorization": f"Bearer {user_token}"},
        )

        assert response.status_code == 403


class TestChapterManagement:
    """Test chapter CRUD operations (admin only)."""

    @pytest.mark.asyncio
    async def test_create_chapter_success(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test creating a new chapter as admin."""
        response = await client.post(
            "/api/v1/admin/chapters",
            json={
                "name": "Northern Chapter",
                "icon": "compass",
                "description": "Guild chapter in the north",
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Northern Chapter"
        assert data["icon"] == "compass"
        assert data["description"] == "Guild chapter in the north"
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    @pytest.mark.asyncio
    async def test_create_chapter_unauthenticated(self, client: AsyncClient) -> None:
        """Test creating chapter without authentication."""
        response = await client.post(
            "/api/v1/admin/chapters",
            json={"name": "Test Chapter"},
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_chapter_non_admin(
        self, client: AsyncClient, user_token: str
    ) -> None:
        """Test creating chapter as non-admin user."""
        response = await client.post(
            "/api/v1/admin/chapters",
            json={"name": "Test Chapter"},
            headers={"Authorization": f"Bearer {user_token}"},
        )

        assert response.status_code == 403
        assert "admin role required" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_create_chapter_duplicate_name(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test creating chapter with duplicate name."""
        # Create first chapter
        chapter = Chapter(name="Unique Chapter", icon="star")
        db_session.add(chapter)
        await db_session.commit()

        # Try to create second chapter with same name (case-insensitive)
        response = await client.post(
            "/api/v1/admin/chapters",
            json={"name": "unique chapter"},  # Different case
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_update_chapter_success(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test updating a chapter as admin."""
        # Create chapter
        chapter = Chapter(name="Original Chapter", icon="old", description="Old")
        db_session.add(chapter)
        await db_session.commit()
        await db_session.refresh(chapter)

        # Update chapter
        response = await client.put(
            f"/api/v1/admin/chapters/{chapter.id}",
            json={
                "name": "Updated Chapter",
                "icon": "new",
                "description": "New description",
            },
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Chapter"
        assert data["icon"] == "new"
        assert data["description"] == "New description"

    @pytest.mark.asyncio
    async def test_update_chapter_partial(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test partial update of chapter (only name)."""
        # Create chapter
        chapter = Chapter(name="Original", icon="star", description="Desc")
        db_session.add(chapter)
        await db_session.commit()
        await db_session.refresh(chapter)

        # Update only name
        response = await client.put(
            f"/api/v1/admin/chapters/{chapter.id}",
            json={"name": "New Chapter Name"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "New Chapter Name"
        assert data["icon"] == "star"  # Unchanged
        assert data["description"] == "Desc"  # Unchanged

    @pytest.mark.asyncio
    async def test_update_chapter_not_found(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test updating non-existent chapter."""
        from uuid import uuid4

        fake_id = uuid4()

        response = await client.put(
            f"/api/v1/admin/chapters/{fake_id}",
            json={"name": "New Name"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_chapter_duplicate_name(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test updating chapter to existing name."""
        # Create two chapters
        chap1 = Chapter(name="Chapter One")
        chap2 = Chapter(name="Chapter Two")
        db_session.add_all([chap1, chap2])
        await db_session.commit()
        await db_session.refresh(chap2)

        # Try to rename chap2 to chap1's name
        response = await client.put(
            f"/api/v1/admin/chapters/{chap2.id}",
            json={"name": "Chapter One"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 400
        assert "already exists" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_delete_chapter_success(
        self, client: AsyncClient, admin_token: str, db_session: AsyncSession
    ) -> None:
        """Test deleting a chapter."""
        # Create chapter
        chapter = Chapter(name="Deletable Chapter")
        db_session.add(chapter)
        await db_session.commit()
        await db_session.refresh(chapter)

        # Delete chapter
        response = await client.delete(
            f"/api/v1/admin/chapters/{chapter.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_delete_chapter_not_found(
        self, client: AsyncClient, admin_token: str
    ) -> None:
        """Test deleting non-existent chapter."""
        from uuid import uuid4

        fake_id = uuid4()

        response = await client.delete(
            f"/api/v1/admin/chapters/{fake_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_chapter_non_admin(
        self, client: AsyncClient, user_token: str, db_session: AsyncSession
    ) -> None:
        """Test deleting chapter as non-admin."""
        chapter = Chapter(name="Test Chapter")
        db_session.add(chapter)
        await db_session.commit()
        await db_session.refresh(chapter)

        response = await client.delete(
            f"/api/v1/admin/chapters/{chapter.id}",
            headers={"Authorization": f"Bearer {user_token}"},
        )

        assert response.status_code == 403
