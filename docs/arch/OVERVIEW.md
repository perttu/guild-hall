# Architecture Overview - Guild Hall Refactoring

**Project:** Guild Hall
**Phase:** Backend Refactoring
**Status:** Planning Complete
**Last Updated:** 2026-02-10

---

## Executive Summary

Guild Hall is undergoing an architectural refactoring to achieve vendor independence by migrating from a Supabase-dependent frontend-only architecture to a full-stack architecture with a custom FastAPI backend. This refactoring maintains 100% feature parity while improving testability, scalability, and operational flexibility.

**Transformation:**
```
BEFORE: Next.js → Supabase (database + auth + realtime)
AFTER:  Next.js → FastAPI Backend → PostgreSQL
```

**Reference Implementation:** Guild Hall 2 (`/Users/perttu/study/siivous/orchestrator/projects/guild-hall2`) serves as the architectural blueprint.

---

## Current Architecture (Before)

### System Overview
```
┌─────────────────────────────────────────────────────────────┐
│                       Frontend (Next.js 15)                 │
│  ┌────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │   Pages    │  │ Server       │  │  React Query      │  │
│  │ Components │←→│ Actions      │←→│  Hooks            │  │
│  └────────────┘  └──────────────┘  └───────────────────┘  │
│                         ↓                                    │
│                  Supabase Client SDK                        │
└────────────────────────┼────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                    Supabase Platform                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐ │
│  │ PostgreSQL   │  │ Auth         │  │ Realtime         │ │
│  │ + RLS        │  │ (Email/Pass) │  │ Subscriptions    │ │
│  └──────────────┘  └──────────────┘  └──────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

**Limitations:**
- Vendor lock-in to Supabase platform
- Business logic constrained by RLS policies
- No service layer for complex workflows
- Limited testing capabilities (E2E only)
- Auth tied to Supabase Auth provider
- Real-time dependent on Supabase infrastructure

---

## Target Architecture (After)

### System Overview
```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (Next.js 15)                    │
│  ┌────────────┐  ┌──────────────┐  ┌───────────────────┐  │
│  │   Pages    │  │  API Service │  │  React Query      │  │
│  │ Components │←→│  Layer       │←→│  Hooks            │  │
│  └────────────┘  └──────────────┘  └───────────────────┘  │
│                         ↓                                    │
│                    REST API Calls (JWT auth)                │
└────────────────────────┼────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                FastAPI Backend (Python 3.11+)               │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                   API Layer (v1)                      │  │
│  │  /auth  /quests  /objectives  /gm  /users           │  │
│  └─────────────────────┬────────────────────────────────┘  │
│                        ↓                                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Middleware Stack                         │  │
│  │  Auth | CORS | Rate Limit | Logging | Metrics       │  │
│  └─────────────────────┬────────────────────────────────┘  │
│                        ↓                                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Service Layer                            │  │
│  │  QuestService | AuthService | GameService           │  │
│  └─────────────────────┬────────────────────────────────┘  │
│                        ↓                                     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │          Repository Layer (SQLAlchemy 2.0)            │  │
│  │  Async DB access | Transaction management            │  │
│  └─────────────────────┬────────────────────────────────┘  │
└────────────────────────┼────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│               PostgreSQL 15+ (Local or Supabase)            │
│  Tables: users, quests, user_quests, objectives, etc.      │
└─────────────────────────────────────────────────────────────┘
         ↑                         ↑
         │                         │
┌────────┴──────┐         ┌────────┴──────┐
│  Redis        │         │  ARQ Worker   │
│  Task Queue   │         │  (Background) │
└───────────────┘         └───────────────┘
```

**Benefits:**
- ✅ Vendor independence (can switch PostgreSQL providers)
- ✅ Full control over business logic
- ✅ Service layer for complex workflows
- ✅ Comprehensive testing (unit + integration + E2E)
- ✅ Custom JWT auth (provider-agnostic)
- ✅ Scalable architecture with task queue

---

## Technology Stack

### Backend (New)
| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| **Framework** | FastAPI | latest | Async-first web framework |
| **Language** | Python | 3.11+ | Type-safe backend language |
| **ORM** | SQLAlchemy | 2.0 | Async database ORM |
| **Migrations** | Alembic | latest | Database migration tool |
| **Validation** | Pydantic | v2 | Request/response schemas |
| **Testing** | pytest | latest | Unit/integration testing |
| **DB Driver** | asyncpg | latest | Async PostgreSQL driver |
| **Linting** | ruff | latest | Fast Python linter |
| **Type Checking** | mypy | latest | Static type checking |
| **Task Queue** | Redis + ARQ | latest | Background job processing |

### Frontend (Unchanged)
| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| **Framework** | Next.js | 15 | React framework with App Router |
| **Language** | TypeScript | 5.x | Type-safe frontend |
| **State** | React Query | 5.x | Server state management |
| **UI** | Tailwind CSS + shadcn/ui | latest | Styling and components |
| **Testing** | Vitest + Playwright | latest | Unit and E2E testing |

### Database
| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| **Primary** | PostgreSQL | 15+ | Relational database |
| **Driver** | asyncpg | latest | Async Python driver |
| **Migrations** | Alembic | latest | Schema versioning |
| **Schema** | 143 tables/migrations | - | Converted from Supabase |

### Infrastructure
| Component | Technology | Version | Purpose |
|-----------|-----------|---------|---------|
| **Containers** | Docker + Compose | latest | Dev environment |
| **Cache/Queue** | Redis | 7 | Task queue + rate limiting |
| **Worker** | ARQ | latest | Background job processor |
| **Email** | Mailjet | latest | Transactional emails |
| **Monitoring** | Structlog | latest | JSON logging |

---

## Component Architecture

### Backend Directory Structure
```
code/backend/
├── src/app/
│   ├── main.py                    # FastAPI app factory
│   ├── api/v1/
│   │   ├── endpoints/
│   │   │   ├── auth.py            # Authentication endpoints
│   │   │   ├── quests.py          # Quest management
│   │   │   ├── objectives.py     # Objective tracking
│   │   │   ├── gm.py              # GM tools
│   │   │   ├── users.py           # User management
│   │   │   ├── achievements.py    # Achievement system
│   │   │   ├── leaderboard.py    # Rankings
│   │   │   └── notifications.py  # In-app notifications
│   │   └── router.py              # API route aggregator
│   ├── core/
│   │   ├── config.py              # Settings (Pydantic)
│   │   ├── security.py            # JWT auth utilities
│   │   ├── middleware.py          # Auth, CORS, rate limit
│   │   ├── exception_handlers.py # Error responses
│   │   ├── logging.py             # Structured logging
│   │   └── metrics.py             # Performance tracking
│   ├── db/
│   │   ├── models/
│   │   │   ├── user.py            # User model
│   │   │   ├── quest.py           # Quest model
│   │   │   ├── user_quest.py     # Quest progress
│   │   │   ├── objective.py      # Objective model
│   │   │   ├── user_objective.py # Objective progress
│   │   │   ├── achievement.py    # Achievement definitions
│   │   │   ├── notification.py   # Notification model
│   │   │   └── ...                # Other models
│   │   ├── repositories/          # Data access layer
│   │   ├── seeds/                 # Demo data
│   │   ├── base.py                # Base classes
│   │   └── session.py             # DB connection
│   ├── schemas/
│   │   ├── auth.py                # Auth request/response
│   │   ├── quest.py               # Quest DTOs
│   │   ├── objective.py           # Objective DTOs
│   │   ├── user.py                # User DTOs
│   │   └── ...                    # Other schemas
│   ├── services/
│   │   ├── auth.py                # Authentication logic
│   │   ├── quest.py               # Quest business logic
│   │   ├── objective.py           # Objective logic
│   │   ├── gamification.py       # Points, achievements
│   │   ├── notification.py       # Notification service
│   │   ├── email.py               # Email sending
│   │   └── task_queue.py          # Background jobs
│   └── utils/                     # Helper functions
├── alembic/
│   ├── versions/                  # Migration files
│   └── env.py                     # Alembic config
├── tests/
│   ├── unit/                      # Unit tests
│   ├── integration/              # Integration tests
│   └── conftest.py                # Test fixtures
├── docker-compose.dev.yml         # Dev environment
├── Dockerfile                     # Backend image
├── requirements.txt               # Dependencies
├── pyproject.toml                 # Build config
└── alembic.ini                    # Migration config
```

### Frontend Changes
```
code/frontend/src/
├── services/
│   └── api.ts                     # NEW: API client wrapper
├── lib/
│   ├── api-client.ts              # NEW: HTTP client with auth
│   └── hooks/                     # MODIFIED: Use API instead of Supabase
└── (rest unchanged)
```

---

## Core Models

### User
```python
class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String)
    display_name: Mapped[str] = mapped_column(String)
    avatar_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    points: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    # Relationships
    user_quests: Mapped[List["UserQuest"]] = relationship(back_populates="user")
    user_objectives: Mapped[List["UserObjective"]] = relationship(back_populates="user")
    achievements: Mapped[List["UserAchievement"]] = relationship(back_populates="user")
```

### Quest
```python
class Quest(Base):
    __tablename__ = "quests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    title: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(Text)
    points: Mapped[int] = mapped_column(Integer)
    difficulty: Mapped[str] = mapped_column(String)  # easy, medium, hard
    status: Mapped[str] = mapped_column(String)  # draft, published, archived
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id"))
    acceptance_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    completion_days: Mapped[int] = mapped_column(Integer)

    # Relationships
    objectives: Mapped[List["Objective"]] = relationship(back_populates="quest")
    user_quests: Mapped[List["UserQuest"]] = relationship(back_populates="quest")
```

### UserQuest (Progress Tracking)
```python
class UserQuest(Base):
    __tablename__ = "user_quests"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    quest_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quests.id"), primary_key=True)
    status: Mapped[str] = mapped_column(String)  # accepted, completed, abandoned
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    abandoned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    # Relationships
    user: Mapped["User"] = relationship(back_populates="user_quests")
    quest: Mapped["Quest"] = relationship(back_populates="user_quests")
```

See `DATA_FLOW.md` for complete model relationships.

---

## Service Layer Pattern

Each feature domain has a dedicated service with business logic:

```python
# Example: QuestService
class QuestService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def accept_quest(self, user_id: UUID, quest_id: UUID) -> UserQuest:
        # 1. Authorization: Check quest is published
        quest = await self.db.get(Quest, quest_id)
        if quest.status != "published":
            raise ValueError("Quest not available")

        # 2. Business logic: Check deadline
        if quest.acceptance_deadline and quest.acceptance_deadline < datetime.now():
            raise ValueError("Quest acceptance deadline passed")

        # 3. Check existing progress
        existing = await self.db.execute(
            select(UserQuest).where(
                UserQuest.user_id == user_id,
                UserQuest.quest_id == quest_id
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError("Quest already accepted")

        # 4. Create user_quest record
        user_quest = UserQuest(
            user_id=user_id,
            quest_id=quest_id,
            status="accepted",
            accepted_at=datetime.now()
        )
        self.db.add(user_quest)

        # 5. Side effects: Create notification
        notification = Notification(
            user_id=user_id,
            type="quest_accepted",
            reference_id=quest_id
        )
        self.db.add(notification)

        await self.db.commit()
        return user_quest
```

**Benefits:**
- Business logic isolated from API layer (testable)
- Reusable across multiple endpoints
- Clear separation of concerns
- Transaction management centralized

---

## Authentication Flow

### JWT Token Strategy
```
1. User Registration/Login
   Frontend → POST /api/v1/auth/register or /login
             ↓
   Backend:  - Validate credentials
             - Generate access token (30 min)
             - Generate refresh token (30 days)
             - Return both tokens
             ↓
   Frontend: - Store tokens in localStorage (V1)
             - Include in Authorization header for all requests

2. Authenticated Request
   Frontend → GET /api/v1/quests (with Authorization: Bearer {token})
             ↓
   Middleware: - Extract and validate JWT
               - Check expiration
               - Extract user_id from token payload
               - Attach user to request context
             ↓
   Endpoint: - Access request.state.user
             - Execute business logic

3. Token Refresh
   Frontend → POST /api/v1/auth/refresh (with refresh token)
             ↓
   Backend:  - Validate refresh token
             - Generate new access token
             - Return new access token
```

**Security:**
- Access tokens expire in 30 minutes
- Refresh tokens expire in 30 days
- JWT secret key stored in environment
- Rate limiting on auth endpoints (5 req/min)

---

## Testing Strategy

### Unit Tests (80% coverage target)
```python
# tests/unit/services/test_quest_service.py
async def test_accept_quest_success():
    # Given: Published quest, authenticated user
    quest = create_test_quest(status="published")
    user = create_test_user()

    # When: User accepts quest
    service = QuestService(db)
    result = await service.accept_quest(user.id, quest.id)

    # Then: UserQuest created with correct status
    assert result.status == "accepted"
    assert result.user_id == user.id
    assert result.quest_id == quest.id
```

### Integration Tests
```python
# tests/integration/api/test_quest_endpoints.py
async def test_accept_quest_endpoint(client):
    # Given: Published quest, authenticated user with JWT
    quest = await create_quest(status="published")
    token = create_access_token(user_id=test_user.id)

    # When: POST /api/v1/quests/{id}/accept
    response = await client.post(
        f"/api/v1/quests/{quest.id}/accept",
        headers={"Authorization": f"Bearer {token}"}
    )

    # Then: 200 OK with user_quest data
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "accepted"
```

### E2E Tests (Playwright)
```typescript
// tests/e2e/quest-flow.spec.ts
test('complete quest flow', async ({ page }) => {
  // Login
  await page.goto('/login')
  await page.fill('[name=email]', 'user@example.com')
  await page.fill('[name=password]', 'password123')
  await page.click('button[type=submit]')

  // Accept quest
  await page.goto('/bounty-board')
  await page.click('button:has-text("Accept Quest")')

  // Submit evidence
  await page.goto('/my-quests')
  await page.click('text=Quest Title')
  await page.fill('[name=evidence]', 'Completed objective')
  await page.click('button:has-text("Submit Evidence")')

  // Verify success
  await expect(page.locator('text=Evidence submitted')).toBeVisible()
})
```

---

## Deployment Architecture

### Development Environment (Docker Compose)
```yaml
services:
  postgres:      # PostgreSQL 15
  redis:         # Redis 7 (task queue)
  backend:       # FastAPI app (port 8001)
  worker:        # ARQ background worker
  frontend:      # Next.js app (port 3001)
  minio:         # S3-compatible storage (V2)
  mailhog:       # Email testing
```

**Start command:**
```bash
cd /Users/perttu/study/siivous/orchestrator/projects/guild-hall
docker-compose up
```

**Services:**
- Backend: http://localhost:8001 (with /docs for Swagger)
- Frontend: http://localhost:3001
- MailHog UI: http://localhost:8025

---

## Security Considerations

### Authentication
- ✅ JWT tokens with expiration
- ✅ Refresh token rotation
- ✅ Password hashing (bcrypt)
- ✅ Rate limiting on auth endpoints (5 req/min)

### Authorization
- ✅ Service-layer permission checks
- ✅ Role-based access control (user, gm, admin)
- ✅ Resource ownership validation

### Input Validation
- ✅ Pydantic schemas on all inputs
- ✅ SQL injection prevention (SQLAlchemy ORM)
- ✅ XSS prevention (framework defaults)

### Infrastructure
- ✅ CORS configured for frontend origin only
- ✅ Security headers (HSTS, CSP, X-Frame-Options)
- ✅ Rate limiting (100 req/min per user)
- ✅ Structured logging with correlation IDs

---

## Migration Path

See `docs/INTENT.md` for detailed 7-tier implementation plan:
1. **Tier 1**: Foundation (FastAPI, auth, migrations)
2. **Tier 2**: Core Features (quests, objectives)
3. **Tier 3**: Gamification (points, achievements)
4. **Tier 4**: GM Tools
5. **Tier 5**: User Management
6. **Tier 6**: Frontend Integration
7. **Tier 7**: Production Readiness

---

## Reference Materials

**Guild Hall 2 Blueprint:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall2/code/backend/`
- Use as template for FastAPI structure, models, services

**Current Guild Hall:**
- `/Users/perttu/study/siivous/orchestrator/projects/guild-hall/`
- Supabase migrations: `supabase/migrations/` (143 files)
- Business logic patterns: `src/lib/actions/`

---

**Architecture Status:** ✅ Approved
**Next Step:** Generate USER_STORIES.md from this architecture
