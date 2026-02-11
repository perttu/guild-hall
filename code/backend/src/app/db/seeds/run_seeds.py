"""Database seeding script for demo accounts and sample data.

Creates demo users, categories, quests with objectives, and achievements.
Designed to be idempotent - can run multiple times safely using upsert patterns.

Usage:
    python -m app.db.seeds.run_seeds
"""

import asyncio
import os
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.db.models import Achievement, Category, Objective, Quest, SkillTier, User


async def seed_users(session: AsyncSession) -> dict[str, UUID]:
    """
    Create demo users with different roles.

    Returns:
        dict: Mapping of user emails to their UUIDs
    """
    users_data: list[dict[str, Any]] = [
        {
            "email": "admin@example.com",
            "password": "password123",
            "display_name": "Admin User",
            "role": "admin",
            "points": 0,
        },
        {
            "email": "gm@example.com",
            "password": "password123",
            "display_name": "Game Master",
            "role": "gm",
            "points": 0,
        },
        {
            "email": "user1@example.com",
            "password": "password123",
            "display_name": "User One",
            "role": "user",
            "points": 150,
        },
        {
            "email": "user2@example.com",
            "password": "password123",
            "display_name": "User Two",
            "role": "user",
            "points": 75,
        },
    ]

    user_ids = {}

    for user_data in users_data:
        email = user_data["email"]
        password = user_data["password"]
        display_name = user_data["display_name"]
        role = user_data["role"]
        points = user_data["points"]

        # Check if user already exists (idempotent)
        result = await session.execute(select(User).where(User.email == email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            user_ids[email] = existing_user.id
            print(f"✓ User {email} already exists")
        else:
            # Create new user with hashed password
            user = User(
                email=email,
                hashed_password=hash_password(password),
                display_name=display_name,
                role=role,
                points=points,
            )
            session.add(user)
            await session.flush()
            user_ids[email] = user.id
            print(f"+ Created user {email} ({role})")

    await session.commit()
    return user_ids


async def seed_categories(session: AsyncSession) -> dict[str, UUID]:
    """
    Create quest categories.

    Returns:
        dict: Mapping of category names to their UUIDs
    """
    categories_data: list[dict[str, str]] = [
        {"name": "Learning", "icon": "📚", "description": "Educational quests"},
        {"name": "Coding", "icon": "💻", "description": "Programming challenges"},
        {"name": "Fitness", "icon": "💪", "description": "Physical wellness"},
        {"name": "Writing", "icon": "✍️", "description": "Creative writing tasks"},
        {"name": "Design", "icon": "🎨", "description": "Visual design projects"},
    ]

    category_ids = {}

    for cat_data in categories_data:
        # Check if category already exists (idempotent)
        result = await session.execute(
            select(Category).where(Category.name == cat_data["name"])
        )
        existing_category = result.scalar_one_or_none()

        if existing_category:
            category_ids[cat_data["name"]] = existing_category.id
            print(f"✓ Category {cat_data['name']} already exists")
        else:
            category = Category(
                name=cat_data["name"],
                icon=cat_data["icon"],
                description=cat_data["description"],
            )
            session.add(category)
            await session.flush()
            category_ids[cat_data["name"]] = category.id
            print(f"+ Created category {cat_data['name']}")

    await session.commit()
    return category_ids


async def seed_quests(
    session: AsyncSession, category_ids: dict[str, UUID]
) -> list[UUID]:
    """
    Create sample quests with objectives.

    Args:
        category_ids: Mapping of category names to UUIDs

    Returns:
        list: List of created quest UUIDs
    """
    quests_data: list[dict[str, Any]] = [
        {
            "title": "Python Fundamentals",
            "description": "Master the basics of Python programming",
            "category": "Coding",
            "points": 100,
            "difficulty": "easy",
            "status": "published",
            "objectives": [
                {
                    "title": "Complete Python Basics Tutorial",
                    "description": "Finish the official Python tutorial",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "link",
                },
                {
                    "title": "Write 5 Simple Programs",
                    "description": "Create basic Python scripts",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Pass Python Quiz",
                    "description": "Score 80% or higher",
                    "order": 3,
                    "evidence_required": False,
                    "evidence_type": "none",
                },
            ],
        },
        {
            "title": "Daily Reading Habit",
            "description": "Build a consistent reading practice",
            "category": "Learning",
            "points": 75,
            "difficulty": "easy",
            "status": "published",
            "objectives": [
                {
                    "title": "Read 20 Pages Daily",
                    "description": "Maintain streak for 7 days",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Write Book Summary",
                    "description": "Summarize key takeaways",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "text_or_link",
                    "depends_on": 1,  # Depends on previous objective
                },
            ],
        },
        {
            "title": "30-Day Fitness Challenge",
            "description": "Improve physical fitness",
            "category": "Fitness",
            "points": 200,
            "difficulty": "medium",
            "status": "published",
            "objectives": [
                {
                    "title": "Complete Workout Plan",
                    "description": "Follow structured routine",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Track Progress Photos",
                    "description": "Weekly progress documentation",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                },
                {
                    "title": "Reach Target Weight",
                    "description": "Achieve fitness goal",
                    "order": 3,
                    "evidence_required": False,
                    "evidence_type": "none",
                    "depends_on": 1,
                },
            ],
        },
        {
            "title": "Blog Post Series",
            "description": "Write and publish blog content",
            "category": "Writing",
            "points": 150,
            "difficulty": "medium",
            "status": "published",
            "objectives": [
                {
                    "title": "Choose Topic",
                    "description": "Select blog post theme",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Write Draft",
                    "description": "Complete 1000-word article",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "text",
                    "depends_on": 1,
                },
                {
                    "title": "Edit and Publish",
                    "description": "Final review and publication",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 2,
                },
            ],
        },
        {
            "title": "Logo Design Project",
            "description": "Create professional logo",
            "category": "Design",
            "points": 125,
            "difficulty": "medium",
            "status": "published",
            "objectives": [
                {
                    "title": "Research Brand Identity",
                    "description": "Gather inspiration and requirements",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Create 3 Concepts",
                    "description": "Initial design variations",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 1,
                },
                {
                    "title": "Finalize Design",
                    "description": "Deliver final logo files",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 2,
                },
                {
                    "title": "Create Brand Guidelines",
                    "description": "Document usage rules",
                    "order": 4,
                    "evidence_required": False,
                    "evidence_type": "none",
                    "depends_on": 3,
                },
            ],
        },
        {
            "title": "Build REST API",
            "description": "Create production-ready API",
            "category": "Coding",
            "points": 250,
            "difficulty": "hard",
            "status": "published",
            "objectives": [
                {
                    "title": "Design API Schema",
                    "description": "Plan endpoints and data models",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Implement Core Endpoints",
                    "description": "CRUD operations",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 1,
                },
                {
                    "title": "Add Authentication",
                    "description": "JWT-based auth",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 2,
                },
                {
                    "title": "Write API Tests",
                    "description": "Unit and integration tests",
                    "order": 4,
                    "evidence_required": True,
                    "evidence_type": "link",
                },
                {
                    "title": "Deploy to Production",
                    "description": "Cloud deployment",
                    "order": 5,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 3,
                },
            ],
        },
        {
            "title": "Learn TypeScript",
            "description": "Master TypeScript fundamentals",
            "category": "Coding",
            "points": 100,
            "difficulty": "easy",
            "status": "published",
            "objectives": [
                {
                    "title": "Complete TS Basics Course",
                    "description": "Official TypeScript handbook",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "link",
                },
                {
                    "title": "Convert JS Project to TS",
                    "description": "Migrate existing codebase",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 1,
                },
            ],
        },
        {
            "title": "Creative Writing Workshop",
            "description": "Short story writing",
            "category": "Writing",
            "points": 100,
            "difficulty": "medium",
            "status": "published",
            "objectives": [
                {
                    "title": "Write Opening Scene",
                    "description": "Hook the reader",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Develop Characters",
                    "description": "Create character profiles",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Complete First Draft",
                    "description": "2000-word story",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "text",
                    "depends_on": 1,
                },
            ],
        },
        {
            "title": "Algorithm Practice",
            "description": "Solve coding challenges",
            "category": "Coding",
            "points": 150,
            "difficulty": "hard",
            "status": "published",
            "objectives": [
                {
                    "title": "Solve 10 Easy Problems",
                    "description": "LeetCode easy tier",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "link",
                },
                {
                    "title": "Solve 5 Medium Problems",
                    "description": "LeetCode medium tier",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 1,
                },
                {
                    "title": "Solve 2 Hard Problems",
                    "description": "LeetCode hard tier",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 2,
                },
            ],
        },
        {
            "title": "UI/UX Design Fundamentals",
            "description": "Learn design principles",
            "category": "Design",
            "points": 100,
            "difficulty": "easy",
            "status": "published",
            "objectives": [
                {
                    "title": "Study Design Patterns",
                    "description": "Common UI patterns",
                    "order": 1,
                    "evidence_required": True,
                    "evidence_type": "text",
                },
                {
                    "title": "Create Wireframes",
                    "description": "Low-fidelity mockups",
                    "order": 2,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 1,
                },
                {
                    "title": "Build Prototype",
                    "description": "Interactive mockup",
                    "order": 3,
                    "evidence_required": True,
                    "evidence_type": "link",
                    "depends_on": 2,
                },
            ],
        },
    ]

    quest_ids = []

    for quest_data in quests_data:
        # Check if quest already exists (idempotent)
        result = await session.execute(
            select(Quest).where(Quest.title == quest_data["title"])
        )
        existing_quest = result.scalar_one_or_none()

        if existing_quest:
            quest_ids.append(existing_quest.id)
            print(f"✓ Quest '{quest_data['title']}' already exists")
            continue

        # Create quest
        quest = Quest(
            title=quest_data["title"],
            description=quest_data["description"],
            category_id=category_ids[quest_data["category"]],
            points=quest_data["points"],
            difficulty=quest_data["difficulty"],
            status=quest_data["status"],
        )
        session.add(quest)
        await session.flush()

        # Create objectives with dependency tracking
        objective_map: dict[int, Objective] = {}  # order -> objective instance

        for obj_data in quest_data["objectives"]:
            objective = Objective(
                quest_id=quest.id,
                title=obj_data["title"],
                description=obj_data["description"],
                order=obj_data["order"],
                evidence_required=obj_data["evidence_required"],
                evidence_type=obj_data["evidence_type"],
            )

            # Handle dependencies (reference by order number)
            if "depends_on" in obj_data:
                depends_on_order = obj_data["depends_on"]
                if depends_on_order in objective_map:
                    objective.depends_on_id = objective_map[depends_on_order].id

            session.add(objective)
            await session.flush()  # Get ID for dependency tracking
            objective_map[obj_data["order"]] = objective

        quest_ids.append(quest.id)
        obj_count = len(quest_data["objectives"])
        print(f"+ Created quest '{quest_data['title']}' with {obj_count} objectives")

    await session.commit()
    return quest_ids


async def seed_achievements(session: AsyncSession) -> list[UUID]:
    """
    Create achievement definitions with diverse criteria types.

    Criteria types supported:
    - quests_completed: {"type": "quests_completed", "threshold": int}
    - points_earned: {"type": "points_earned", "threshold": int}
    - objectives_completed: {"type": "objectives_completed", "threshold": int}
    - leaderboard_rank: {"type": "leaderboard_rank", "threshold": int}
    - streak_days: {"type": "streak_days", "threshold": int}

    Returns:
        list: List of created achievement UUIDs
    """
    achievements_data: list[dict[str, Any]] = [
        # Quests completed achievements
        {
            "name": "First Steps",
            "description": "Complete your first quest",
            "badge_id": "first-quest",
            "criteria": {"type": "quests_completed", "threshold": 1},
            "rarity": "common",
            "points": 10,
        },
        {
            "name": "Quest Enthusiast",
            "description": "Complete 5 quests",
            "badge_id": "quest-enthusiast",
            "criteria": {"type": "quests_completed", "threshold": 5},
            "rarity": "uncommon",
            "points": 25,
        },
        {
            "name": "Quest Master",
            "description": "Complete 10 quests",
            "badge_id": "quest-master",
            "criteria": {"type": "quests_completed", "threshold": 10},
            "rarity": "rare",
            "points": 50,
        },
        # Points earned achievements
        {
            "name": "Century Club",
            "description": "Earn 100 points",
            "badge_id": "century",
            "criteria": {"type": "points_earned", "threshold": 100},
            "rarity": "common",
            "points": 20,
        },
        {
            "name": "Point Hoarder",
            "description": "Earn 500 points",
            "badge_id": "point-hoarder",
            "criteria": {"type": "points_earned", "threshold": 500},
            "rarity": "rare",
            "points": 100,
        },
        {
            "name": "Overachiever",
            "description": "Earn 1000 points",
            "badge_id": "overachiever",
            "criteria": {"type": "points_earned", "threshold": 1000},
            "rarity": "epic",
            "points": 200,
        },
        # Objectives completed achievements
        {
            "name": "Task Completer",
            "description": "Complete 10 objectives",
            "badge_id": "task-completer",
            "criteria": {"type": "objectives_completed", "threshold": 10},
            "rarity": "common",
            "points": 15,
        },
        {
            "name": "Objective Master",
            "description": "Complete 50 objectives",
            "badge_id": "objective-master",
            "criteria": {"type": "objectives_completed", "threshold": 50},
            "rarity": "uncommon",
            "points": 50,
        },
        # Leaderboard rank achievements
        {
            "name": "Top 10",
            "description": "Reach top 10 on the leaderboard",
            "badge_id": "top-10",
            "criteria": {"type": "leaderboard_rank", "threshold": 10},
            "rarity": "rare",
            "points": 100,
        },
        {
            "name": "Top 3",
            "description": "Reach top 3 on the leaderboard",
            "badge_id": "top-3",
            "criteria": {"type": "leaderboard_rank", "threshold": 3},
            "rarity": "epic",
            "points": 250,
        },
        {
            "name": "Champion",
            "description": "Reach #1 on the leaderboard",
            "badge_id": "champion",
            "criteria": {"type": "leaderboard_rank", "threshold": 1},
            "rarity": "legendary",
            "points": 500,
        },
        # Streak days achievements
        {
            "name": "Week Warrior",
            "description": "Maintain a 7-day streak",
            "badge_id": "week-warrior",
            "criteria": {"type": "streak_days", "threshold": 7},
            "rarity": "uncommon",
            "points": 50,
        },
        {
            "name": "Month Master",
            "description": "Maintain a 30-day streak",
            "badge_id": "month-master",
            "criteria": {"type": "streak_days", "threshold": 30},
            "rarity": "epic",
            "points": 200,
        },
    ]

    achievement_ids = []

    for ach_data in achievements_data:
        # Check if achievement already exists (idempotent)
        result = await session.execute(
            select(Achievement).where(Achievement.name == ach_data["name"])
        )
        existing_achievement = result.scalar_one_or_none()

        if existing_achievement:
            achievement_ids.append(existing_achievement.id)
            print(f"✓ Achievement '{ach_data['name']}' already exists")
        else:
            achievement = Achievement(
                name=ach_data["name"],
                description=ach_data["description"],
                badge_id=ach_data["badge_id"],
                criteria=ach_data["criteria"],
                rarity=ach_data["rarity"],
                points=ach_data["points"],
            )
            session.add(achievement)
            await session.flush()
            achievement_ids.append(achievement.id)
            print(f"+ Created achievement '{ach_data['name']}' ({ach_data['rarity']})")

    await session.commit()
    return achievement_ids


async def seed_skill_tiers(session: AsyncSession) -> dict[str, UUID]:
    """
    Create skill tier definitions.

    Returns:
        dict: Mapping of tier names to their UUIDs
    """
    tiers_data: list[dict[str, Any]] = [
        {
            "name": "Novice",
            "min_points": 0,
            "icon": "🌱",
            "color": "#94A3B8",
            "description": "Just starting your journey",
        },
        {
            "name": "Apprentice",
            "min_points": 100,
            "icon": "⚡",
            "color": "#3B82F6",
            "description": "Learning the ropes",
        },
        {
            "name": "Journeyman",
            "min_points": 500,
            "icon": "🔥",
            "color": "#8B5CF6",
            "description": "Competent and capable",
        },
        {
            "name": "Expert",
            "min_points": 1000,
            "icon": "⭐",
            "color": "#F59E0B",
            "description": "Highly skilled",
        },
        {
            "name": "Master",
            "min_points": 5000,
            "icon": "💎",
            "color": "#10B981",
            "description": "Elite performer",
        },
        {
            "name": "Grandmaster",
            "min_points": 10000,
            "icon": "👑",
            "color": "#EF4444",
            "description": "Legendary status",
        },
    ]

    tier_ids = {}

    for tier_data in tiers_data:
        # Check if tier already exists (idempotent)
        result = await session.execute(
            select(SkillTier).where(SkillTier.name == tier_data["name"])
        )
        existing_tier = result.scalar_one_or_none()

        if existing_tier:
            tier_ids[tier_data["name"]] = existing_tier.id
            print(f"✓ Tier {tier_data['name']} already exists")
        else:
            tier = SkillTier(
                name=tier_data["name"],
                min_points=tier_data["min_points"],
                icon=tier_data["icon"],
                color=tier_data["color"],
                description=tier_data["description"],
            )
            session.add(tier)
            await session.flush()
            tier_ids[tier_data["name"]] = tier.id
            tier_name = tier_data["name"]
            tier_points = tier_data["min_points"]
            print(f"+ Created tier {tier_name} ({tier_points} points)")

    await session.commit()
    return tier_ids


async def main() -> None:
    """
    Main seeding function.

    Creates database engine, runs all seed functions in order,
    and handles cleanup.
    """
    # Get database URL from environment
    database_url = os.environ.get(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/guild_hall",
    )

    print("\n🌱 Starting database seeding...")
    print(f"📊 Database: {database_url.split('@')[-1]}\n")

    # Create async engine
    engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
    )

    # Create session factory
    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    try:
        async with async_session_maker() as session:
            # Seed in order (respecting foreign key constraints)
            print("🎖️  Seeding skill tiers...")
            tier_ids = await seed_skill_tiers(session)
            print(f"   → {len(tier_ids)} tiers total\n")

            print("👥 Seeding users...")
            user_ids = await seed_users(session)
            print(f"   → {len(user_ids)} users total\n")

            print("📁 Seeding categories...")
            category_ids = await seed_categories(session)
            print(f"   → {len(category_ids)} categories total\n")

            print("🎯 Seeding quests and objectives...")
            quest_ids = await seed_quests(session, category_ids)
            print(f"   → {len(quest_ids)} quests total\n")

            print("🏆 Seeding achievements...")
            achievement_ids = await seed_achievements(session)
            print(f"   → {len(achievement_ids)} achievements total\n")

        print("✅ Database seeding completed successfully!\n")

        # Print demo account information
        print("📝 Demo Accounts:")
        print("   Admin:    admin@example.com    / password123")
        print("   GM:       gm@example.com       / password123")
        print("   User 1:   user1@example.com    / password123")
        print("   User 2:   user2@example.com    / password123")
        print()

    except Exception as e:
        print(f"\n❌ Error during seeding: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
