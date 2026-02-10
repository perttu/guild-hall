# User Stories - Guild Hall Refactoring

**Project:** Guild Hall
**Status:** Ready for Implementation
**Total Stories:** 47
**Last Updated:** 2026-02-10

---

## Overview

This document contains user stories for migrating Guild Hall from a Supabase-dependent frontend-only architecture to a vendor-independent FastAPI backend + PostgreSQL architecture.

**Reference Implementation:** `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/`
**Current Codebase:** `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/`

---

## Tier 1: Foundation (Weeks 1-2)

### US-001: FastAPI Project Setup
**As a** developer
**I want** a FastAPI project with proper structure and configuration
**So that** I have a solid foundation for building the backend

**Acceptance Criteria:**
- Directory structure created at `code/backend/` following guild-hall2 pattern
- `main.py` with FastAPI app factory
- `requirements.txt` with: fastapi, uvicorn[standard], sqlalchemy[asyncio], alembic, pydantic[email], asyncpg, python-jose[cryptography], passlib[bcrypt], python-multipart, structlog
- `pyproject.toml` with project metadata and tool configs (ruff, mypy)
- Settings class in `src/app/core/config.py` with pydantic-settings
- Verify: `cd code/backend && python -m pip install -r requirements.txt` succeeds

**Priority:** 1 - Critical
**Dependencies:** None
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/main.py`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/requirements.txt`

---

### US-002: Docker Compose Development Environment
**As a** developer
**I want** a Docker Compose setup for local development
**So that** I can run all services (postgres, redis, backend, frontend) consistently

**Acceptance Criteria:**
- `docker-compose.dev.yml` created with services: postgres, redis, backend, worker, frontend
- PostgreSQL 15 service on port 5432 with healthcheck
- Redis 7 service on port 6379 with healthcheck
- Backend service on port 8001 with volume mounts for hot reload
- Frontend service on port 3001 (adapted from current Next.js setup)
- Environment variables configured (DATABASE_URL, JWT_SECRET_KEY, etc.)
- Verify: `docker-compose up` starts all services successfully

**Priority:** 1 - Critical
**Dependencies:** US-001
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/docker-compose.dev.yml`

---

### US-003: Alembic Database Migrations Setup
**As a** developer
**I want** Alembic configured for database migrations
**So that** I can manage schema changes in a version-controlled way

**Acceptance Criteria:**
- Alembic initialized in `code/backend/alembic/`
- `alembic.ini` configured with async PostgreSQL driver
- `env.py` configured to import SQLAlchemy models
- Database connection uses asyncpg driver: `postgresql+asyncpg://user:pass@host/db`
- Empty initial migration generated with `alembic revision --autogenerate`
- Verify: `alembic upgrade head` runs without errors

**Priority:** 1 - Critical
**Dependencies:** US-001, US-002
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/alembic.ini`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/alembic/env.py`

---

### US-004: Core Database Models (User, Quest)
**As a** developer
**I want** SQLAlchemy models for core entities
**So that** I can interact with the database using the ORM

**Acceptance Criteria:**
- `User` model in `src/app/db/models/user.py` with fields: id (UUID), email, hashed_password, display_name, avatar_url, points, created_at
- `Quest` model in `src/app/db/models/quest.py` with fields: id, title, description, points, difficulty, status, category_id, acceptance_deadline, completion_days
- `UserQuest` model in `src/app/db/models/user_quest.py` with fields: user_id, quest_id, status, accepted_at, completed_at, abandoned_at
- Models use SQLAlchemy 2.0 `Mapped` syntax with type hints
- Base class in `src/app/db/base.py` with UUID and timestamp mixins
- Verify: Models import without errors, `alembic revision --autogenerate` detects tables

**Priority:** 1 - Critical
**Dependencies:** US-003
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/models/user.py`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/models/quest.py`
- Current schema: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/`

---

### US-005: Additional Database Models (Objectives, Achievements)
**As a** developer
**I want** models for objectives, achievements, and gamification
**So that** the complete database schema is represented in code

**Acceptance Criteria:**
- `Objective` model with fields: id, quest_id, title, description, evidence_required, evidence_type, depends_on_id
- `UserObjective` model with fields: user_id, objective_id, status, submitted_at, reviewed_at, feedback
- `Achievement` model with fields: id, name, description, badge_id, criteria (JSONB)
- `UserAchievement` model with fields: user_id, achievement_id, unlocked_at
- `Notification` model with fields: id, user_id, type, reference_id, read_at
- `Category` model with fields: id, name, icon, description
- Relationships defined between models (foreign keys, back_populates)
- Verify: `alembic revision --autogenerate -m "add core models"` generates migration

**Priority:** 1 - Critical
**Dependencies:** US-004
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/models/`
- Current schema: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/`

---

### US-006: JWT Authentication Implementation
**As a** developer
**I want** JWT token generation and validation
**So that** I can secure API endpoints with stateless authentication

**Acceptance Criteria:**
- `security.py` in `src/app/core/` with functions: create_access_token, verify_token, hash_password, verify_password
- JWT tokens use HS256 algorithm with secret from environment
- Access tokens expire in 30 minutes
- Refresh tokens expire in 30 days
- Password hashing uses bcrypt via passlib
- Verify: Unit tests pass for token creation and verification

**Priority:** 1 - Critical
**Dependencies:** US-001
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/core/security.py`

---

### US-007: Auth Middleware (JWT Verification)
**As a** developer
**I want** middleware to validate JWT tokens on protected routes
**So that** only authenticated users can access protected endpoints

**Acceptance Criteria:**
- Auth middleware in `src/app/core/middleware.py` extracts JWT from Authorization header
- Middleware validates token and attaches user_id to `request.state.user_id`
- Returns 401 Unauthorized if token invalid or missing
- Auth dependency function `get_current_user()` for endpoint injection
- Verify: Integration test shows 401 for missing token, 200 with valid token

**Priority:** 1 - Critical
**Dependencies:** US-006
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/core/middleware.py`

---

### US-008: Additional Middleware (CORS, Rate Limiting, Logging)
**As a** developer
**I want** middleware for CORS, rate limiting, and logging
**So that** the API is secure and observable

**Acceptance Criteria:**
- CORS middleware configured for localhost:3001 origin
- Rate limiting middleware: 100 req/min per user (5 req/min for /auth/*)
- Correlation ID middleware adds unique ID to each request
- Structured logging middleware logs request/response with correlation ID
- Metrics middleware tracks request latency and status codes
- Middleware stack order: Correlation → Metrics → Rate Limit → CORS → Auth
- Verify: `curl -v http://localhost:8001/health` shows CORS headers

**Priority:** 1 - Critical
**Dependencies:** US-007
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/core/middleware.py`

---

### US-009: Testing Infrastructure (pytest fixtures)
**As a** developer
**I want** pytest configured with fixtures for testing
**So that** I can write unit and integration tests

**Acceptance Criteria:**
- `tests/conftest.py` with fixtures: `db_session`, `async_client`, `test_user`, `test_quest`
- `tests/unit/` and `tests/integration/` directories created
- Test database URL configured (separate from dev database)
- Factory functions for creating test data
- Async test support with pytest-asyncio
- Verify: `pytest --collect-only` discovers test structure
- Verify: Sample test `tests/unit/test_sample.py` passes

**Priority:** 1 - Critical
**Dependencies:** US-004
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/tests/conftest.py`

---

### US-010: Database Seeding (Demo Accounts)
**As a** developer
**I want** seed scripts to populate demo data
**So that** I can test the application with realistic data

**Acceptance Criteria:**
- Seed script in `src/app/db/seeds/run_seeds.py`
- Creates demo users: admin@example.com, gm@example.com, user1@example.com, user2@example.com
- Creates sample quests with objectives
- Creates categories (learning, coding, fitness, etc.)
- Creates sample achievements
- All passwords set to "password123" for development
- Verify: `python -m app.db.seeds.run_seeds` populates database
- Verify: Can login with demo accounts via API

**Priority:** 1 - Critical
**Dependencies:** US-004, US-005
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/seeds/`
- Current seed data patterns: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/tests/mocks/`

---

## Tier 2: Core Features (Weeks 3-4)

### US-011: Auth Endpoints (Register, Login, Refresh)
**As a** user
**I want** to register, login, and refresh my session
**So that** I can authenticate with the backend

**Acceptance Criteria:**
- POST `/api/v1/auth/register` with email, password, display_name → returns access_token, refresh_token
- POST `/api/v1/auth/login` with email, password → returns access_token, refresh_token
- POST `/api/v1/auth/refresh` with refresh_token → returns new access_token
- Pydantic schemas for AuthRegister, AuthLogin, AuthToken responses
- Password validation: min 8 chars
- Email validation: valid email format
- Rate limit: 5 requests per minute on auth endpoints
- Verify: `curl -X POST http://localhost:8001/api/v1/auth/register` with JSON body succeeds
- Verify: Integration test covers register → login → refresh flow

**Priority:** 1 - Critical
**Dependencies:** US-006, US-007
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/auth.py`
- Current patterns: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/auth.ts`

---

### US-012: Quest List Endpoint (Browse Quests)
**As a** user
**I want** to browse published quests
**So that** I can find quests to accept

**Acceptance Criteria:**
- GET `/api/v1/quests` returns list of published quests
- Query parameters: category_id, difficulty, search (title/description), limit, offset
- Response includes: id, title, description, points, difficulty, category, objectives_count
- Only quests with status="published" returned
- Pagination with default limit=20, max=100
- Verify: `curl http://localhost:8001/api/v1/quests` returns JSON array
- Verify: Filter by category works: `/api/v1/quests?category_id=xxx`
- Verify: Search works: `/api/v1/quests?search=python`

**Priority:** 1 - Critical
**Dependencies:** US-004, US-011
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/quests.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/quests.ts`

---

### US-013: Quest Detail Endpoint
**As a** user
**I want** to view detailed information about a quest
**So that** I can decide if I want to accept it

**Acceptance Criteria:**
- GET `/api/v1/quests/{quest_id}` returns full quest details
- Response includes: all quest fields + objectives array + category object
- Returns 404 if quest not found
- Returns 403 if quest status is "draft" (unless requester is GM)
- Objectives include: id, title, description, evidence_required, evidence_type, depends_on_id
- Verify: `curl http://localhost:8001/api/v1/quests/{id}` returns quest with objectives
- Verify: Draft quest returns 403 for normal user

**Priority:** 1 - Critical
**Dependencies:** US-012
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/quests.py`

---

### US-014: Quest Acceptance Endpoint
**As a** user
**I want** to accept a quest
**So that** I can start working on it and track my progress

**Acceptance Criteria:**
- POST `/api/v1/quests/{quest_id}/accept` (requires auth)
- Creates UserQuest record with status="accepted", accepted_at=now
- Validates: quest is published, not past acceptance_deadline, user hasn't already accepted
- Creates notification for user
- Returns UserQuest with calculated deadline (accepted_at + quest.completion_days)
- Returns 400 if quest already accepted
- Returns 400 if acceptance deadline passed
- Verify: Integration test accepts quest and creates UserQuest record
- Verify: Second acceptance attempt returns 400

**Priority:** 1 - Critical
**Dependencies:** US-013
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/quests.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/quest-completion.ts`

---

### US-015: Quest Service Layer (Business Logic)
**As a** developer
**I want** a service layer for quest business logic
**So that** logic is reusable and testable

**Acceptance Criteria:**
- `QuestService` class in `src/app/services/quest.py`
- Methods: get_published_quests, get_quest_by_id, accept_quest, complete_quest, abandon_quest
- Service handles: authorization checks, business rules, side effects (notifications)
- Service uses repository pattern for data access
- All business logic moved from endpoints to service
- Verify: Unit tests for QuestService methods pass (mocked database)
- Verify: accept_quest enforces all business rules

**Priority:** 1 - Critical
**Dependencies:** US-014
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/services/`

---

### US-016: My Quests Endpoint (User Progress)
**As a** user
**I want** to view my accepted quests
**So that** I can see what I'm working on

**Acceptance Criteria:**
- GET `/api/v1/user/quests` (requires auth)
- Query parameter: status (accepted, completed, abandoned)
- Returns array of UserQuest with embedded Quest and objectives progress
- Includes calculated fields: objectives_completed, objectives_total, completion_percentage
- Sorted by accepted_at descending
- Verify: Returns only current user's quests
- Verify: Filter by status works

**Priority:** 1 - Critical
**Dependencies:** US-014
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/user.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/quests.ts`

---

### US-017: Objective Progress Endpoint
**As a** user
**I want** to view my progress on quest objectives
**So that** I know what tasks I need to complete

**Acceptance Criteria:**
- GET `/api/v1/user/quests/{quest_id}/objectives` (requires auth)
- Returns array of objectives with user progress (UserObjective)
- Includes: objective details, status (locked/unlocked/submitted/completed), evidence, feedback
- Locked objectives shown but marked as unavailable (dependencies not met)
- Verify: Returns correct lock status based on objective dependencies
- Verify: Returns 404 if user hasn't accepted quest

**Priority:** 1 - Critical
**Dependencies:** US-016
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/objectives.py`

---

### US-018: Evidence Submission Endpoint
**As a** user
**I want** to submit evidence for an objective
**So that** a GM can review my work

**Acceptance Criteria:**
- POST `/api/v1/user/objectives/{objective_id}/submit` (requires auth)
- Request body: evidence_text (text or URL)
- Creates/updates UserObjective with status="submitted", submitted_at=now
- Validates: objective belongs to accepted quest, objective is unlocked, evidence meets requirements
- Creates notification for GMs
- Returns updated UserObjective
- Verify: Can submit text evidence
- Verify: Can submit URL evidence
- Verify: Cannot submit for locked objective (returns 400)

**Priority:** 1 - Critical
**Dependencies:** US-017
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/objectives.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/evidence.ts`

---

### US-019: Objective Completion Logic (Dependencies)
**As a** developer
**I want** objective unlock logic based on dependencies
**So that** objectives unlock in the correct order

**Acceptance Criteria:**
- Service method `check_objective_unlocked(user_id, objective_id)` returns bool
- Objective unlocked if: depends_on_id is null OR dependency objective status is "completed"
- Dependency chains work (A → B → C)
- Method used by evidence submission to validate
- Verify: Unit test with 3 objectives (A, B depends on A, C depends on B)
- Verify: Cannot submit evidence for locked objective

**Priority:** 1 - Critical
**Dependencies:** US-018
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/services/objective.py`
- Current logic: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check for objective unlock functions)

---

### US-020: Quest Completion Endpoint
**As a** user
**I want** to complete a quest
**So that** I can earn rewards (points, achievements)

**Acceptance Criteria:**
- POST `/api/v1/user/quests/{quest_id}/complete` (requires auth)
- Validates: all required objectives completed
- Updates UserQuest: status="completed", completed_at=now
- Awards points to user
- Checks and unlocks achievements
- Creates completion notification
- Returns completed UserQuest with points earned
- Verify: Cannot complete if objectives not done (returns 400)
- Verify: Points added to user total
- Verify: Quest completion triggers achievement check

**Priority:** 1 - Critical
**Dependencies:** US-019
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/quests.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/quest-completion.ts`

---

## Tier 3: Gamification (Weeks 5-6)

### US-021: Points Calculation Service
**As a** developer
**I want** a service to calculate and award points
**So that** points are consistently awarded across the system

**Acceptance Criteria:**
- `GamificationService` in `src/app/services/gamification.py`
- Method `award_points(user_id, amount, reason, reference_id)` updates user.points
- Method `calculate_quest_points(quest)` returns points based on difficulty and objectives
- Point transactions logged (optional: point_history table)
- Verify: Unit test shows points added correctly
- Verify: Integration test shows quest completion awards points

**Priority:** 2 - High
**Dependencies:** US-020
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/services/gamification.py`

---

### US-022: Achievement System (Definitions)
**As a** developer
**I want** achievement definitions in the database
**So that** users can unlock achievements based on criteria

**Acceptance Criteria:**
- Achievement model has criteria as JSONB field (e.g., `{"quests_completed": 10}`)
- Seed script creates achievements: "First Quest", "10 Quests", "100 Points", "Leaderboard Top 10"
- Achievement criteria types: quests_completed, points_earned, objectives_completed, rank
- Method `check_achievement_unlocked(user_id, achievement_id)` evaluates criteria
- Verify: Seed script populates 10+ achievements
- Verify: Criteria evaluation logic works for each type

**Priority:** 2 - High
**Dependencies:** US-021
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/models/achievement.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check for achievements table)

---

### US-023: Achievement Unlocking Service
**As a** developer
**I want** automatic achievement checking
**So that** achievements unlock when users meet criteria

**Acceptance Criteria:**
- Method `check_and_unlock_achievements(user_id, trigger_event)` checks all relevant achievements
- Called after: quest completed, points awarded, rank changed
- Creates UserAchievement record with unlocked_at=now
- Creates notification for user
- Avoids duplicate unlocks (check existing UserAchievement)
- Verify: Quest completion triggers achievement check
- Verify: "First Quest" unlocks after first quest completed
- Verify: Duplicate unlock doesn't create second record

**Priority:** 2 - High
**Dependencies:** US-022
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/services/gamification.py`

---

### US-024: User Achievements Endpoint
**As a** user
**I want** to view my unlocked achievements
**So that** I can see my progress and accomplishments

**Acceptance Criteria:**
- GET `/api/v1/user/achievements` (requires auth)
- Returns array of unlocked achievements with unlock dates
- Includes achievement details: name, description, badge_id, rarity
- Sorted by unlocked_at descending
- Verify: Returns only current user's achievements
- Verify: Returns empty array for new user

**Priority:** 2 - High
**Dependencies:** US-023
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/achievements.py`

---

### US-025: Leaderboard Endpoint
**As a** user
**I want** to view the leaderboard
**So that** I can see top players and my rank

**Acceptance Criteria:**
- GET `/api/v1/leaderboard` returns top 100 users by points
- Response includes: rank, display_name, points, avatar_url, quests_completed, achievements_count
- Respects privacy settings: exclude users with leaderboard_visible=false
- Query parameter: period (all_time, month, week)
- Verify: Users sorted by points descending
- Verify: Users with leaderboard_visible=false excluded
- Verify: Rank calculated correctly (ties handled)

**Priority:** 2 - High
**Dependencies:** US-021
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/leaderboard.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/leaderboard.ts`

---

### US-026: Skill Tier System (Calculation)
**As a** developer
**I want** automatic skill tier updates based on points
**So that** users see their progression

**Acceptance Criteria:**
- `SkillTier` model with fields: id, name, min_points, icon, color
- Seed script creates tiers: Novice (0), Apprentice (100), Journeyman (500), Expert (1000), Master (5000)
- Method `calculate_user_tier(points)` returns appropriate tier
- Method `update_user_tier(user_id)` checks and updates if tier changed
- Called after points awarded
- Verify: User with 150 points gets "Apprentice" tier
- Verify: Tier update creates notification

**Priority:** 2 - High
**Dependencies:** US-021
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/services/gamification.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check skill_tier_config table)

---

### US-027: Activity Streak Tracking
**As a** developer
**I want** to track user activity streaks
**So that** users are encouraged to stay engaged

**Acceptance Criteria:**
- `UserStreak` model with fields: user_id, current_streak, longest_streak, last_activity_date
- Method `update_streak(user_id)` called on quest acceptance, objective submission, evidence review
- Streak increments if last_activity_date is yesterday, resets if >1 day gap
- Longest streak updated if current_streak exceeds it
- Verify: Daily activity increases streak
- Verify: Missed day resets streak to 0
- Verify: Longest streak preserved

**Priority:** 2 - High
**Dependencies:** US-021
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/db/models/user_streak.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check user_streaks table)

---

### US-028: Notification System (Create and List)
**As a** user
**I want** to receive in-app notifications
**So that** I'm informed of important events

**Acceptance Criteria:**
- GET `/api/v1/notifications` (requires auth) returns user's notifications
- Response includes: id, type, message, reference_id, read_at, created_at
- Notifications sorted by created_at descending
- Query parameter: unread_only (bool)
- Notification types: quest_accepted, evidence_submitted, evidence_reviewed, achievement_unlocked, tier_updated
- Verify: Returns only current user's notifications
- Verify: Unread filter works

**Priority:** 2 - High
**Dependencies:** US-011
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/notifications.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/notification.ts`

---

### US-029: Mark Notification as Read
**As a** user
**I want** to mark notifications as read
**So that** I can track which notifications I've seen

**Acceptance Criteria:**
- POST `/api/v1/notifications/{notification_id}/read` (requires auth)
- Updates notification.read_at = now
- Returns updated notification
- POST `/api/v1/notifications/read-all` marks all user notifications as read
- Verify: Single notification marked as read
- Verify: Read-all marks multiple notifications

**Priority:** 2 - High
**Dependencies:** US-028
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/notifications.py`

---

## Tier 4: GM Tools (Weeks 7-8)

### US-030: GM Quest Creation Endpoint
**As a** GM
**I want** to create new quests
**So that** users have content to engage with

**Acceptance Criteria:**
- POST `/api/v1/gm/quests` (requires GM role)
- Request body: title, description, points, difficulty, category_id, acceptance_deadline, completion_days, objectives[]
- Creates quest with status="draft"
- Creates associated objectives
- Returns created quest with id
- Validates: user has GM role, required fields present
- Verify: GM can create quest
- Verify: Non-GM gets 403 Forbidden

**Priority:** 2 - High
**Dependencies:** US-011
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/gm.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/gm/quests.ts`

---

### US-031: GM Quest Management (Edit, Publish, Archive)
**As a** GM
**I want** to edit, publish, and archive quests
**So that** I can manage quest lifecycle

**Acceptance Criteria:**
- PUT `/api/v1/gm/quests/{quest_id}` updates quest (requires GM role)
- POST `/api/v1/gm/quests/{quest_id}/publish` sets status="published"
- POST `/api/v1/gm/quests/{quest_id}/archive` sets status="archived"
- Cannot edit published quest without first unpublishing
- Cannot archive quest with active user_quests
- Verify: GM can edit draft quest
- Verify: Publishing draft makes it visible to users
- Verify: Cannot archive quest with active progress (returns 400)

**Priority:** 2 - High
**Dependencies:** US-030
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/gm.py`

---

### US-032: GM Evidence Review Queue
**As a** GM
**I want** to see all submitted evidence awaiting review
**So that** I can review and approve user work

**Acceptance Criteria:**
- GET `/api/v1/gm/evidence/queue` (requires GM role)
- Returns array of UserObjective with status="submitted"
- Includes: user info, quest title, objective title, evidence_text, submitted_at
- Sorted by submitted_at ascending (oldest first)
- Query parameters: quest_id, user_id (optional filters)
- Pagination supported
- Verify: Returns submitted evidence across all quests
- Verify: Filtered by quest_id returns only that quest's evidence

**Priority:** 2 - High
**Dependencies:** US-018
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/gm.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/gm/review.ts`

---

### US-033: GM Evidence Approval/Rejection
**As a** GM
**I want** to approve or reject submitted evidence
**So that** users receive feedback on their work

**Acceptance Criteria:**
- POST `/api/v1/gm/evidence/{user_objective_id}/approve` (requires GM role)
- POST `/api/v1/gm/evidence/{user_objective_id}/reject` with feedback (required)
- Approve: sets status="completed", reviewed_at=now, unlocks dependent objectives
- Reject: sets status="rejected", reviewed_at=now, stores feedback
- Creates notification for user
- Returns updated UserObjective
- Verify: Approval unlocks next objective
- Verify: Rejection requires feedback (returns 400 if missing)
- Verify: User receives notification

**Priority:** 2 - High
**Dependencies:** US-032
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/gm.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/gm/review.ts`

---

### US-034: Extension Request Handling
**As a** GM
**I want** to grant deadline extensions
**So that** users who need more time can continue

**Acceptance Criteria:**
- POST `/api/v1/gm/quests/{user_quest_id}/extend` (requires GM role)
- Request body: additional_days (integer)
- Updates UserQuest calculated deadline
- Creates notification for user
- Returns updated UserQuest with new deadline
- Verify: Extension adds days to deadline
- Verify: User notified of extension

**Priority:** 2 - High
**Dependencies:** US-032
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/gm.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/gm/extension.ts`

---

### US-035: GM Role Management (Admin)
**As an** admin
**I want** to assign GM role to users
**So that** they can manage quests and review evidence

**Acceptance Criteria:**
- POST `/api/v1/admin/users/{user_id}/roles` (requires admin role)
- Request body: role ("gm" or "user")
- Creates/updates user_roles record
- Returns updated user
- Verify: Admin can assign GM role
- Verify: GM role grants access to GM endpoints
- Verify: Non-admin gets 403 Forbidden

**Priority:** 2 - High
**Dependencies:** US-007
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/admin.py`

---

## Tier 5: User Management & Settings (Weeks 9-10)

### US-036: User Profile Endpoints (Get and Update)
**As a** user
**I want** to view and update my profile
**So that** I can customize my account

**Acceptance Criteria:**
- GET `/api/v1/user/profile` (requires auth) returns user profile
- PUT `/api/v1/user/profile` (requires auth) updates profile fields
- Updateable fields: display_name, avatar_url, bio
- Cannot update: email, points, id, created_at
- Verify: Can update display_name
- Verify: Cannot update points (ignored if in request)
- Verify: Returns 401 if not authenticated

**Priority:** 3 - Medium
**Dependencies:** US-011
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/user.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/profile.ts`

---

### US-037: Privacy Settings
**As a** user
**I want** to control my privacy settings
**So that** I can choose what information is visible

**Acceptance Criteria:**
- `PrivacySettings` model with fields: user_id, profile_visible, leaderboard_visible
- GET `/api/v1/user/privacy` (requires auth) returns privacy settings
- PUT `/api/v1/user/privacy` (requires auth) updates settings
- Leaderboard endpoint respects leaderboard_visible setting
- Public profile endpoint respects profile_visible setting
- Verify: User can opt out of leaderboard
- Verify: Leaderboard excludes opted-out users

**Priority:** 3 - Medium
**Dependencies:** US-025, US-036
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/user.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check privacy_settings table)

---

### US-038: Email Preferences
**As a** user
**I want** to control email notifications
**So that** I receive only the emails I want

**Acceptance Criteria:**
- `EmailPreferences` model with fields: user_id, weekly_progress_enabled, per_event_enabled
- GET `/api/v1/user/email-preferences` (requires auth) returns preferences
- PUT `/api/v1/user/email-preferences` (requires auth) updates preferences
- Email service checks preferences before sending
- Verify: User can disable weekly progress emails
- Verify: Email service respects preferences

**Priority:** 3 - Medium
**Dependencies:** US-036
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/user.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/` (check user_email_preferences table)

---

### US-039: Data Export Endpoint (GDPR)
**As a** user
**I want** to export my data
**So that** I can comply with GDPR and have a backup

**Acceptance Criteria:**
- GET `/api/v1/user/export` (requires auth) returns all user data as JSON
- Includes: profile, quests, objectives, achievements, notifications, points history
- Response is complete JSON export suitable for backup/portability
- Verify: Export includes all user-related data
- Verify: Export can be downloaded as JSON file

**Priority:** 3 - Medium
**Dependencies:** US-036
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/user.py`
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/actions/export.ts`

---

### US-040: Category and Chapter Management (Admin)
**As an** admin
**I want** to manage categories and chapters
**So that** quests are organized

**Acceptance Criteria:**
- POST `/api/v1/admin/categories` creates new category
- PUT `/api/v1/admin/categories/{id}` updates category
- DELETE `/api/v1/admin/categories/{id}` deletes category (if no quests)
- Similar endpoints for chapters
- Verify: Admin can create category
- Verify: Cannot delete category with quests (returns 400)
- Verify: Non-admin gets 403 Forbidden

**Priority:** 3 - Medium
**Dependencies:** US-035
**Complexity:** Small
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/src/app/api/v1/endpoints/admin.py`

---

## Tier 6: Frontend Integration (Weeks 11-12)

### US-041: Frontend API Client
**As a** developer
**I want** a centralized API client for the frontend
**So that** API calls are consistent and maintainable

**Acceptance Criteria:**
- Create `src/services/api-client.ts` with axios instance
- Configure base URL, timeout, interceptors
- Request interceptor adds Authorization header from localStorage
- Response interceptor handles 401 (token expired) and refreshes token
- Error handling wrapper returns consistent error format
- Verify: API client adds auth header automatically
- Verify: 401 response triggers token refresh

**Priority:** 3 - Medium
**Dependencies:** US-011
**Complexity:** Medium
**Reference Files:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/frontend/src/services/api-client.ts`

---

### US-042: Replace Supabase Auth with Backend Auth
**As a** developer
**I want** frontend auth to use backend API
**So that** Supabase Auth dependency is removed

**Acceptance Criteria:**
- Update `src/lib/auth/` to call backend `/api/v1/auth/*` endpoints
- Replace `supabase.auth.signUp` with `POST /auth/register`
- Replace `supabase.auth.signInWithPassword` with `POST /auth/login`
- Store tokens in localStorage (access_token, refresh_token)
- Update auth context to use backend session
- Remove `@supabase/auth-helpers-nextjs` dependency
- Verify: Login flow works with backend
- Verify: Protected routes check backend JWT

**Priority:** 3 - Medium
**Dependencies:** US-041
**Complexity:** Medium
**Reference Files:**
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/supabase/`

---

### US-043: Replace Quest Hooks with API Calls
**As a** developer
**I want** quest hooks to use backend API
**So that** Supabase query dependency is removed

**Acceptance Criteria:**
- Update `src/lib/hooks/use-quests.ts` to call `GET /api/v1/quests`
- Update `src/lib/hooks/use-accept-quest.ts` to call `POST /api/v1/quests/{id}/accept`
- Update `src/lib/hooks/use-my-quests.ts` to call `GET /api/v1/user/quests`
- React Query keys updated to match new API structure
- Remove Supabase client imports from quest hooks
- Verify: Quest list page loads from backend
- Verify: Accept quest button calls backend API

**Priority:** 3 - Medium
**Dependencies:** US-041, US-012
**Complexity:** Medium
**Reference Files:**
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/hooks/`

---

### US-044: Replace Objective and Evidence Hooks
**As a** developer
**I want** objective hooks to use backend API
**So that** evidence submission works via backend

**Acceptance Criteria:**
- Update `src/lib/hooks/use-objectives.ts` to call `GET /api/v1/user/quests/{id}/objectives`
- Update `src/lib/hooks/use-submit-evidence.ts` to call `POST /api/v1/user/objectives/{id}/submit`
- Remove Supabase client imports
- Verify: Objectives load from backend
- Verify: Evidence submission calls backend API

**Priority:** 3 - Medium
**Dependencies:** US-043, US-017
**Complexity:** Medium
**Reference Files:**
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/hooks/`

---

### US-045: Replace Gamification Hooks (Leaderboard, Achievements)
**As a** developer
**I want** gamification hooks to use backend API
**So that** leaderboard and achievements load from backend

**Acceptance Criteria:**
- Update `src/lib/hooks/use-leaderboard.ts` to call `GET /api/v1/leaderboard`
- Update `src/lib/hooks/use-achievements.ts` to call `GET /api/v1/user/achievements`
- Remove Supabase client imports
- Verify: Leaderboard loads from backend
- Verify: Achievements load from backend

**Priority:** 3 - Medium
**Dependencies:** US-043, US-025
**Complexity:** Small
**Reference Files:**
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/lib/hooks/`

---

### US-046: Update E2E Tests for Backend API
**As a** developer
**I want** E2E tests to work with backend API
**So that** test coverage is maintained

**Acceptance Criteria:**
- Update Playwright tests to use backend API base URL
- Update auth setup to use JWT tokens (not Supabase session)
- Update test fixtures to seed via backend API
- All existing E2E test scenarios pass
- Verify: `npm run test:e2e` passes all tests
- Verify: Quest flow test (login → accept → submit → complete) passes

**Priority:** 3 - Medium
**Dependencies:** US-044
**Complexity:** Medium
**Reference Files:**
- Current: `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/src/tests/`

---

### US-047: Remove Supabase Dependencies
**As a** developer
**I want** all Supabase dependencies removed
**So that** the refactoring is complete

**Acceptance Criteria:**
- Remove from package.json: `@supabase/supabase-js`, `@supabase/auth-helpers-nextjs`, `@supabase/ssr`
- Delete `src/lib/supabase/` directory
- Search codebase for "supabase" imports - should find none
- Update environment variables (remove Supabase vars)
- Update README with new backend setup instructions
- Verify: `npm install` succeeds
- Verify: `npm run build` succeeds
- Verify: No Supabase imports remain (grep check)

**Priority:** 3 - Medium
**Dependencies:** US-046
**Complexity:** Small

---

## Story Summary

| Tier | Story Count | Total Complexity |
|------|-------------|------------------|
| Tier 1: Foundation | 10 stories | 5 Small, 4 Medium, 1 Small |
| Tier 2: Core Features | 10 stories | 2 Small, 8 Medium |
| Tier 3: Gamification | 9 stories | 5 Small, 4 Medium |
| Tier 4: GM Tools | 6 stories | 2 Small, 4 Medium |
| Tier 5: User Management | 5 stories | 4 Small, 1 Medium |
| Tier 6: Frontend Integration | 7 stories | 1 Small, 6 Medium |
| **Total** | **47 stories** | **19 Small, 28 Medium** |

**Complexity Definitions:**
- **Small:** 1-2 hours, single file or simple logic
- **Medium:** 2-4 hours, multiple files or moderate logic
- **Large:** 4-8 hours, complex logic or many files (intentionally avoided)

---

**Next Step:** Run `RALPH_PROJECT=guild-hall ./scripts/ralph/planner.sh` to convert these stories into `release.json` and `tasks.json`.
