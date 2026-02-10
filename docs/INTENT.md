---
summary: "Refactor Guild Hall from Supabase-dependent architecture to independent FastAPI backend + PostgreSQL for vendor independence and full control"
read_when:
  - You are starting work on Guild Hall refactoring
  - You need to verify if a feature aligns with refactoring goals
  - You are writing new user stories for the migration
  - You need to understand the target architecture
title: "Intent Document - Guild Hall Refactoring"
---

# Project Intent: Guild Hall Refactoring

## Vision

Guild Hall is a **gamified quest and achievement platform** that helps users build skills through structured challenges. Currently built as a frontend-only Next.js application tightly coupled to Supabase, this refactoring project will **migrate to a vendor-independent architecture** with a custom FastAPI backend, enabling full control over business logic, authentication, and infrastructure.

**Core Goal:** Achieve vendor independence while preserving all existing functionality, improving testability, and establishing a foundation for future scalability.

The system will transform from:
- **Current**: Next.js → Supabase (database + auth + real-time) - frontend-only architecture
- **Target**: Next.js → FastAPI Backend → PostgreSQL - full-stack architecture with service layer

**Reference Implementation:** Guild Hall 2 (`/Users/perttu/study/siivous/orchestrator/projects/guild-hall2`) serves as the architectural blueprint for this refactoring.

---

## Primary Use Case: Vendor Independence

### The Problem This Solves

**Vendor Lock-in Risks:**
- Supabase pricing changes could force costly rewrites
- Limited control over business logic (constrained by RLS policies)
- Auth provider locked to Supabase Auth
- Real-time features dependent on Supabase infrastructure
- Difficult to test business logic in isolation
- No service layer for complex workflows

**The Solution:**
- **Backend Ownership**: Custom FastAPI backend owns all business logic
- **Database Flexibility**: Can switch PostgreSQL providers (Supabase, AWS RDS, self-hosted)
- **Auth Independence**: Custom JWT authentication allows provider switching
- **Testing Control**: Unit and integration tests for all business logic
- **Scalability Foundation**: Service layer ready for future features

---

## What This Project Is Building

### A Backend Refactoring (NOT a Rewrite)

**This is NOT:**
- ❌ A full rewrite of Guild Hall
- ❌ Adding new features or changing UX
- ❌ Redesigning the database schema
- ❌ Changing the frontend framework

**This IS:**
- ✅ Migrating business logic from frontend to backend
- ✅ Replacing Supabase client calls with REST API calls
- ✅ Converting RLS policies to service-layer authorization
- ✅ Implementing custom JWT authentication
- ✅ Adding comprehensive testing (unit, integration, E2E)
- ✅ Maintaining feature parity with current Guild Hall
- ✅ Following Guild Hall 2 architecture as blueprint

### Success Criteria

**Technical:**
1. All features work identically to current Guild Hall
2. Zero Supabase client-side dependencies
3. Backend passes 80%+ test coverage (unit + integration)
4. E2E tests pass with backend API
5. All 143 migrations converted to Alembic
6. Custom JWT auth works for all protected routes

**Operational:**
1. Development environment runs via Docker Compose
2. Local PostgreSQL can replace Supabase for development
3. All API endpoints documented (Swagger/ReDoc)
4. Error responses are consistent and validated by tests

---

## Target Users

This is an **infrastructure refactoring** - end users should notice **zero difference**.

**Developer Benefits:**
- Full-stack developers can work on backend logic
- Test-driven development possible with unit tests
- Business logic can be reviewed and tested in isolation
- Service layer makes complex workflows clearer
- Local development doesn't require Supabase account

**Operational Benefits:**
- Can switch database providers without code changes
- Can switch auth providers without rewriting auth
- Can scale backend independently of frontend
- Can add background jobs and task queues
- Can implement rate limiting and monitoring

---

## Core Features (Migration Scope)

All existing Guild Hall features must work identically after refactoring:

### 1. Authentication & Authorization
**Current:** Supabase Auth (email/password) + RLS policies
**Target:** FastAPI JWT auth + service-layer authorization

- Email/password registration and login
- Password reset flow
- Email verification (deferred to V2)
- Role-based access control (user, gm, admin)
- Session management with JWT tokens
- Protected routes (middleware)

### 2. Quest Management
**Current:** Direct Supabase queries + RLS
**Target:** REST API endpoints + service layer

- Browse published quests (filtering, search, categories)
- Accept quests (deadline tracking)
- Complete quests (objective progression)
- Abandon quests
- GM quest creation and editing
- Quest status transitions (draft → published → archived)

### 3. Objective System
**Current:** Supabase queries with dependency logic
**Target:** Backend service handling dependencies

- Objective completion tracking
- Evidence submission (text/links)
- GM review and approval
- Objective dependencies (unlock chains)
- Evidence types (text, link, photo - photo deferred to V2)

### 4. Gamification
**Current:** Supabase functions and triggers
**Target:** Backend services with explicit logic

- Points calculation and awarding
- Achievement unlocking
- Leaderboard rankings with privacy controls
- Skill tier progression
- Activity streaks
- Hall of Fame

### 5. Notifications
**Current:** Supabase Realtime subscriptions
**Target:** REST API with polling (WebSockets deferred to V2)

- In-app notifications
- Notification read/unread status
- Notification types (quest accepted, evidence reviewed, achievement unlocked)

### 6. User Profile & Settings
**Current:** Direct Supabase updates
**Target:** REST API endpoints

- Profile management (display name, avatar, bio)
- Privacy settings (leaderboard visibility, profile visibility)
- Email preferences (weekly progress, per-event emails)
- Data export (GDPR compliance)

### 7. GM Tools
**Current:** Service role client + RLS bypass
**Target:** Backend authorization layer

- Evidence review queue
- Approve/reject evidence with feedback
- Grant deadline extensions
- Manage quests (CRUD operations)
- View user progress

---

## Data Flow (CRITICAL)

### Data Ingestion
**How data enters the system:**

1. **User Registration/Login**
   - Frontend form → `/api/v1/auth/register` or `/api/v1/auth/login`
   - Backend validates credentials
   - Returns JWT access token + refresh token
   - Frontend stores tokens in localStorage (httpOnly cookies in V2)

2. **User Actions (Quest Accept, Evidence Submit, etc.)**
   - Frontend authenticated request → `/api/v1/quests`, `/api/v1/objectives`, etc.
   - JWT token in Authorization header
   - Backend validates token, extracts user ID
   - Backend processes request via service layer

3. **GM Actions (Review Evidence, Create Quest)**
   - Frontend authenticated request → `/api/v1/gm/*` endpoints
   - Backend validates JWT + checks GM role
   - Backend processes via GM service layer

### Data Processing
**Step-by-step pipeline:**

1. **Request Validation**
   - Middleware validates JWT token → extracts user ID
   - Middleware checks rate limits
   - Pydantic schemas validate request body

2. **Authorization Check**
   - Service layer checks permissions (user role, resource ownership)
   - Example: Can user accept this quest? Is quest published? Is user already on quest?

3. **Business Logic Execution**
   - Service layer executes workflow (state transitions, calculations)
   - Example: Accept quest → check deadline → create user_quest record → send notification

4. **Data Persistence**
   - Repository layer (SQLAlchemy) writes to PostgreSQL
   - Async session management
   - Transaction handling for multi-step operations

5. **Side Effects**
   - Notification creation
   - Achievement unlocking checks
   - Points calculation and awarding
   - Email queuing (via task queue)

6. **Response Formation**
   - Pydantic response schemas validate output
   - Consistent JSON structure
   - Error responses with error codes

### Data Output
**How users access results:**

1. **Frontend Display**
   - API responses consumed by React Query hooks
   - Optimistic updates for fast UX
   - Error handling and retry logic

2. **Real-time Updates (V2)**
   - Polling for V1 (notifications endpoint every 30s)
   - WebSockets planned for V2

3. **Email Notifications**
   - Weekly progress digest (Mailjet)
   - GM notification digest (Mailjet)
   - Task queue processes email jobs

4. **Data Export**
   - `/api/v1/user/export` endpoint
   - Returns JSON of all user data (GDPR compliance)

### Multi-tenant Isolation
**Not applicable** - Guild Hall is single-tenant (one community per deployment).

---

## Priority Tiers

### Tier 1: Foundation (MUST HAVE - Weeks 1-2)
**Goal:** Basic backend infrastructure and auth

- **F-001**: FastAPI application setup (Docker, dependencies, config)
- **F-002**: Database setup (PostgreSQL + Alembic migrations)
- **F-003**: Core models (User, Quest, UserQuest, Objective, UserObjective)
- **F-004**: JWT authentication (register, login, token refresh)
- **F-005**: Middleware (auth, CORS, rate limiting, logging)
- **F-006**: Testing infrastructure (pytest, fixtures, factories)

**Acceptance:**
- `docker-compose up` starts backend + database
- Can register user and receive JWT token
- Can authenticate with JWT token
- All migrations run successfully
- Test suite passes with 80%+ coverage

### Tier 2: Core Features (MUST HAVE - Weeks 3-4)
**Goal:** Quest and objective system

- **F-007**: Quest endpoints (list, get, filter by category/difficulty)
- **F-008**: Quest acceptance (create user_quest, deadline tracking)
- **F-009**: Quest completion and abandonment
- **F-010**: Objective endpoints (list for quest, get user progress)
- **F-011**: Evidence submission and tracking
- **F-012**: Objective completion logic (dependency handling)

**Acceptance:**
- Can browse and accept quests via API
- Can submit evidence for objectives
- Objective dependencies unlock correctly
- All endpoints have integration tests
- E2E tests pass for quest flow

### Tier 3: Gamification (MUST HAVE - Weeks 5-6)
**Goal:** Points, achievements, leaderboard

- **F-013**: Points calculation and awarding service
- **F-014**: Achievement definition and unlocking logic
- **F-015**: Leaderboard endpoint (with privacy filters)
- **F-016**: Skill tier progression (automatic tier updates)
- **F-017**: Activity streak tracking
- **F-018**: Notification system (create, list, mark read)

**Acceptance:**
- Points awarded correctly when quests completed
- Achievements unlock based on criteria
- Leaderboard respects privacy settings
- Skill tiers update when points thresholds crossed
- Notifications created for key events

### Tier 4: GM Tools (MUST HAVE - Weeks 7-8)
**Goal:** Game Master workflows

- **F-019**: GM quest management (create, edit, publish, archive)
- **F-020**: Evidence review queue endpoint
- **F-021**: Evidence approval/rejection with feedback
- **F-022**: Extension request handling
- **F-023**: GM role management (admin assigns GM role)

**Acceptance:**
- GMs can create and manage quests
- GMs can review and approve evidence
- GMs can grant deadline extensions
- Authorization prevents non-GMs from accessing GM endpoints

### Tier 5: User Management & Settings (MUST HAVE - Weeks 9-10)
**Goal:** Profile, privacy, preferences

- **F-024**: User profile endpoints (get, update)
- **F-025**: Privacy settings (leaderboard visibility, profile visibility)
- **F-026**: Email preferences (weekly progress, per-event)
- **F-027**: Data export endpoint (GDPR)
- **F-028**: Category and chapter management (admin CRUD)

**Acceptance:**
- Users can update profile and avatar URL
- Privacy settings work in leaderboard
- Email preferences stored correctly
- Data export returns complete user data

### Tier 6: Frontend Integration (MUST HAVE - Weeks 11-12)
**Goal:** Frontend uses backend API (not Supabase)

- **F-029**: Replace Supabase auth with backend auth
- **F-030**: Replace quest hooks with API service calls
- **F-031**: Replace objective hooks with API service calls
- **F-032**: Replace gamification hooks with API service calls
- **F-033**: Update E2E tests for new backend
- **F-034**: Remove all Supabase dependencies from frontend

**Acceptance:**
- All frontend features work via backend API
- No Supabase client imports in frontend code
- E2E tests pass with backend API
- Performance is comparable to current implementation

### Tier 7: Production Readiness (SHOULD HAVE - Week 13+)
**Goal:** Deployment and monitoring

- **F-035**: Structured logging with correlation IDs
- **F-036**: Metrics collection (request latency, status codes)
- **F-037**: Error handling and consistent error responses
- **F-038**: Health check endpoints
- **F-039**: Production Docker setup (multi-stage builds)
- **F-040**: Database connection pooling and optimization

**Acceptance:**
- Logs are structured JSON with correlation IDs
- Metrics available for monitoring
- Health checks report database and service status
- Production Docker image builds successfully

---

## Reusable Components

### Guild Hall 2 (Reference Architecture)
**Location:** `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2`

**Reuse:**
- FastAPI application structure (`code/backend/src/app/`)
- SQLAlchemy models as templates (`code/backend/src/app/db/models/`)
- Alembic migration setup (`code/backend/alembic/`)
- Pydantic schemas (`code/backend/src/app/schemas/`)
- Testing infrastructure (`code/backend/tests/`)
- Docker Compose setup (`code/backend/docker-compose.dev.yml`)
- Service layer patterns (`code/backend/src/app/services/`)
- Middleware setup (`code/backend/src/app/core/middleware.py`)

**DO NOT Reuse:**
- Specific business logic (Guild Hall 2 has different features)
- Frontend code (we keep current Next.js app)
- Deployment configs (we'll create our own)

### Current Guild Hall (Source)
**Location:** `/Users/perttu/study/siivous/orchestrator/projects/guild-hall`

**Reuse:**
- Database schema from 143 Supabase migrations (`supabase/migrations/`)
- Business logic patterns from server actions (`src/lib/actions/`)
- Type definitions (`src/lib/types/`)
- Validation schemas (`src/lib/schemas/`)
- E2E tests as integration test templates (`src/tests/`)
- Demo seed data logic

**Preserve:**
- Next.js frontend (refactor API calls, don't rewrite UI)
- All existing features and UX
- Test coverage (extend to backend)

---

## Technical Constraints

### Platform & Technology
**Backend:**
- **Language:** Python 3.11+
- **Framework:** FastAPI (async-first)
- **ORM:** SQLAlchemy 2.0 (async mode with asyncpg)
- **Migrations:** Alembic
- **Validation:** Pydantic v2
- **Testing:** pytest + pytest-asyncio + httpx
- **Linting:** ruff (black-compatible, 88 chars)
- **Type Checking:** mypy (strict mode)

**Frontend:**
- **Framework:** Next.js 15 (App Router) - KEEP AS IS
- **Language:** TypeScript 5.x - KEEP AS IS
- **State:** React Query 5.x - KEEP AS IS
- **UI:** Tailwind CSS + shadcn/ui - KEEP AS IS
- **Testing:** Vitest + Playwright - EXTEND FOR BACKEND

**Database:**
- **Primary:** PostgreSQL 15+ (Supabase-hosted or local)
- **Driver:** asyncpg (async Python driver)
- **Migrations:** Alembic (convert from Supabase SQL migrations)

**Infrastructure:**
- **Development:** Docker Compose (postgres + backend + redis)
- **Async Jobs:** Redis + ARQ task queue (for emails)
- **Email:** Mailjet (keep current integration)
- **Storage:** Deferred to V2 (current implementation has no file uploads)

### Design Philosophy
- **Async-first:** All database operations async
- **Type-safe:** Python type hints + TypeScript types
- **Testable:** Service layer allows unit testing
- **RESTful:** Standard REST API design
- **Consistent:** Error responses follow standard format
- **Observable:** Structured logging, correlation IDs, metrics

### Performance Requirements
- **API Response Time:** <200ms for read endpoints (p95)
- **API Response Time:** <500ms for write endpoints (p95)
- **Database Queries:** <100ms for single-record lookups (p95)
- **Concurrent Users:** Support 100+ concurrent users (v1 target)

### Security Requirements
- **Authentication:** JWT tokens (access + refresh)
- **Authorization:** Service-layer permission checks
- **Input Validation:** Pydantic schemas on all inputs
- **SQL Injection:** Prevented by SQLAlchemy ORM
- **Rate Limiting:** 100 requests/minute per user (auth: 5/min)
- **CORS:** Configured for frontend origin only
- **Security Headers:** HSTS, CSP, X-Frame-Options

---

## Out of Scope (V1 Refactoring)

### Deferred to V2
- ❌ OAuth authentication (Google/Apple) - keep email/password only
- ❌ Real-time subscriptions (WebSockets) - use polling for V1
- ❌ Photo/video evidence uploads - text and links only
- ❌ Push notifications - in-app only
- ❌ Multi-guild support - single guild per deployment
- ❌ Party/shared quests - individual quests only
- ❌ Mobile apps - web only
- ❌ GraphQL API - REST only for V1

### Explicitly NOT Changing
- ❌ UI/UX redesign - keep exact same frontend
- ❌ Database schema changes - preserve current schema
- ❌ New features - feature parity only
- ❌ Frontend framework migration - keep Next.js
- ❌ Deployment platform - focus on local development first

---

## Success Criteria

### Functional Outcomes
✅ **Feature Parity**: All current Guild Hall features work identically
✅ **Zero Supabase**: No Supabase client dependencies in codebase
✅ **Auth Works**: Users can register, login, reset password via backend
✅ **Quest Flow**: Full quest lifecycle (browse → accept → complete) works
✅ **GM Tools**: GMs can create quests and review evidence
✅ **Gamification**: Points, achievements, leaderboard work correctly

### Technical Outcomes
✅ **Test Coverage**: Backend has 80%+ line coverage (unit + integration)
✅ **E2E Tests Pass**: All Playwright tests pass with backend API
✅ **Error Tests**: API returns valid error responses (4xx, 5xx tested)
✅ **Migrations**: All 143 Supabase migrations converted to Alembic
✅ **API Docs**: Swagger/ReDoc auto-generated and accurate
✅ **Type Safety**: mypy passes strict mode, TypeScript passes strict

### Operational Outcomes
✅ **Docker Dev**: `docker-compose up` starts full environment
✅ **Local DB**: Can use local PostgreSQL (no Supabase required)
✅ **Seed Data**: Demo accounts and quests seed automatically
✅ **Logs**: Structured JSON logging with correlation IDs
✅ **Health Checks**: `/health` endpoint reports service status

### Quality Outcomes
✅ **No Regressions**: E2E tests prove all features still work
✅ **Performance**: API response times meet targets (p95 < 500ms)
✅ **Security**: Rate limiting, auth, input validation all working
✅ **Code Quality**: Ruff linting passes, mypy passes
✅ **Documentation**: All API endpoints documented in Swagger

---

## Migration Strategy

### Phase 1: Backend Foundation (Tier 1)
1. Set up FastAPI project structure (use Guild Hall 2 as template)
2. Configure Docker Compose (postgres + backend + redis)
3. Convert Supabase migrations to Alembic (preserve schema exactly)
4. Implement core models (User, Quest, UserQuest, Objective, UserObjective)
5. Set up JWT authentication (register, login, refresh)
6. Configure testing infrastructure (pytest, factories, fixtures)

### Phase 2: Core API (Tiers 2-5)
1. Implement quest endpoints and service layer
2. Implement objective endpoints and dependency logic
3. Implement gamification services (points, achievements, leaderboard)
4. Implement GM endpoints and authorization
5. Implement user profile and settings endpoints
6. Write unit and integration tests for all services

### Phase 3: Frontend Migration (Tier 6)
1. Create API service layer in frontend (`src/services/api.ts`)
2. Replace Supabase auth with backend auth (one route at a time)
3. Replace Supabase queries with API calls (one feature at a time)
4. Update React Query hooks to use new API
5. Remove Supabase dependencies incrementally
6. Update E2E tests to use backend API

### Phase 4: Production Readiness (Tier 7)
1. Add structured logging and metrics
2. Optimize database queries and connection pooling
3. Add health checks and monitoring endpoints
4. Create production Docker setup
5. Load test and performance optimization
6. Security audit and hardening

---

## Implementation Focus

### For AI Agents Creating Tasks

**Primary Goal:** Migrate Guild Hall from Supabase-dependent architecture to independent FastAPI backend while maintaining 100% feature parity.

**Key Components to Build:**
1. FastAPI backend with service layer architecture
2. Alembic migrations (converted from Supabase)
3. JWT authentication system
4. RESTful API endpoints for all features
5. Comprehensive test suite (unit, integration, E2E)
6. Frontend API integration (replace Supabase calls)

**Success Metric:** E2E tests pass, all features work identically, zero Supabase dependencies, 80%+ test coverage.

**Not Building:** New features, UI changes, schema changes, OAuth, WebSockets, file uploads (all deferred to V2).

**Critical Requirements:**
- Follow Guild Hall 2 architecture (`/Users/perttu/study/siivous/orchestrator/projects/guild-hall2`)
- Preserve current Guild Hall schema exactly (143 migrations in `supabase/migrations/`)
- Maintain feature parity - nothing should break
- Tests must validate responses AND error cases
- Error responses must be consistent and tested

---

## Reference Documentation

**Guild Hall 2 (Blueprint):**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/CLAUDE.md`

**Current Guild Hall (Source):**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/CLAUDE.md`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/supabase/migrations/`
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/docs/`

**Orchestrator System:**
- `/Users/perttu/study/siivous/orchestrator/scripts/ralph/ralph.sh`
- `/Users/perttu/study/siivous/orchestrator/scripts/ralph/CLAUDE.md`
- `/Users/perttu/study/siivous/orchestrator/docs/reference/INTENT_TEMPLATE.md`

---

**Last Updated:** 2026-02-10
**Status:** Intent Definition Complete - Ready for Story Generation
**Next Step:** Generate USER_STORIES.md from this intent using orchestrator planner.sh
