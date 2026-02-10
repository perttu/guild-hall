# Data Flow - Guild Hall Refactoring

**Project:** Guild Hall
**Status:** Approved
**Last Updated:** 2026-02-10

---

## Data Flow Overview

This document describes how data moves through the Guild Hall system from user input through backend processing to storage and output.

---

## Data Ingestion

### 1. User Registration Flow
```
Frontend Form
   ↓ (email, password, display_name)
POST /api/v1/auth/register
   ↓
[Middleware Stack]
   - CORS check (origin validation)
   - Rate limit check (5 req/min)
   ↓
[Auth Endpoint]
   - Validate email format (Pydantic)
   - Validate password strength (min 8 chars)
   - Check email not already registered
   ↓
[Auth Service]
   - Hash password (bcrypt)
   - Create User record
   - Generate JWT access token (30 min expiry)
   - Generate JWT refresh token (30 days expiry)
   ↓
[Database] users table INSERT
   ↓
[Response] {access_token, refresh_token, user: {id, email, display_name}}
   ↓
Frontend stores tokens in localStorage
```

### 2. User Login Flow
```
Frontend Form
   ↓ (email, password)
POST /api/v1/auth/login
   ↓
[Middleware] Rate limit (5 req/min)
   ↓
[Auth Service]
   - Query User by email
   - Verify password (bcrypt compare)
   - Generate new tokens
   ↓
[Response] {access_token, refresh_token, user}
```

### 3. Quest Acceptance Flow
```
Frontend Button Click
   ↓ (quest_id)
POST /api/v1/quests/{quest_id}/accept
   + Authorization: Bearer {token}
   ↓
[Auth Middleware]
   - Extract JWT from header
   - Verify signature
   - Check expiration
   - Extract user_id from payload
   - Attach to request.state.user_id
   ↓
[Quest Endpoint]
   - Extract quest_id from path
   - Call QuestService.accept_quest()
   ↓
[Quest Service - Business Logic]
   1. Query Quest by ID
   2. Validate quest status == "published"
   3. Check acceptance_deadline not passed
   4. Query UserQuest (check not already accepted)
   5. Create UserQuest record
      - status = "accepted"
      - accepted_at = now()
   6. Calculate deadline (now + quest.completion_days)
   7. Create Notification record
      - type = "quest_accepted"
      - reference_id = quest_id
   8. Commit transaction
   ↓
[Database] Writes:
   - user_quests table INSERT
   - notifications table INSERT
   ↓
[Response] UserQuest with calculated deadline
   ↓
Frontend updates UI (React Query cache)
```

### 4. Evidence Submission Flow
```
Frontend Form
   ↓ (objective_id, evidence_text)
POST /api/v1/user/objectives/{objective_id}/submit
   + Authorization: Bearer {token}
   ↓
[Auth Middleware] Validates JWT → user_id
   ↓
[Objective Endpoint]
   - Extract objective_id from path
   - Extract evidence_text from body (Pydantic validation)
   - Call ObjectiveService.submit_evidence()
   ↓
[Objective Service - Business Logic]
   1. Query Objective by ID
   2. Query UserQuest (verify user accepted quest)
   3. Check objective is unlocked:
      - If depends_on_id is null → unlocked
      - Else: Query UserObjective for dependency
              Check status == "completed"
   4. Validate evidence meets requirements:
      - If evidence_type == "text" → check length > 10
      - If evidence_type == "link" → validate URL format
   5. Create/Update UserObjective:
      - status = "submitted"
      - evidence = evidence_text
      - submitted_at = now()
   6. Create Notification for GMs:
      - type = "evidence_submitted"
      - reference_id = objective_id
   7. Commit transaction
   ↓
[Database] Writes:
   - user_objectives table UPSERT
   - notifications table INSERT
   ↓
[Response] Updated UserObjective
```

---

## Data Processing Pipeline

### Request → Response Flow

```
┌──────────────────────────────────────────────────────────┐
│ 1. MIDDLEWARE STACK (Innermost → Outermost)             │
├──────────────────────────────────────────────────────────┤
│ CorrelationIdMiddleware                                  │
│   - Generate unique request ID                           │
│   - Attach to request.state.correlation_id              │
│   - Add to response headers                              │
│                                                           │
│ MetricsMiddleware                                        │
│   - Record request start time                            │
│   - Track latency on response                            │
│   - Increment status code counters                       │
│                                                           │
│ RateLimitMiddleware                                      │
│   - Check Redis: requests count for user in window      │
│   - If exceeded: return 429 Too Many Requests           │
│   - Else: increment counter                             │
│                                                           │
│ CORSMiddleware                                           │
│   - Check Origin header                                  │
│   - If localhost:3001: allow                            │
│   - Add CORS headers to response                        │
│                                                           │
│ AuthMiddleware (on protected routes)                    │
│   - Extract Authorization header                         │
│   - Verify JWT signature                                │
│   - Check expiration                                     │
│   - Attach user_id to request.state                     │
└──────────────────────────────────────────────────────────┘
                         ↓
┌──────────────────────────────────────────────────────────┐
│ 2. API ENDPOINT (FastAPI route handler)                 │
├──────────────────────────────────────────────────────────┤
│ - Extract path/query parameters                          │
│ - Validate request body (Pydantic schema)               │
│ - Extract current user from dependency injection        │
│ - Call service layer method                             │
│ - Return Pydantic response model                        │
└──────────────────────────────────────────────────────────┘
                         ↓
┌──────────────────────────────────────────────────────────┐
│ 3. SERVICE LAYER (Business logic)                       │
├──────────────────────────────────────────────────────────┤
│ Authorization:                                           │
│   - Check user permissions (role-based)                 │
│   - Check resource ownership                            │
│   - Validate business rules                             │
│                                                           │
│ Business Logic:                                          │
│   - Execute workflow steps                              │
│   - State transitions (quest status, etc.)              │
│   - Calculations (points, deadlines, etc.)              │
│   - Dependency checks (objective unlocking)             │
│                                                           │
│ Side Effects:                                            │
│   - Create notifications                                │
│   - Award points                                        │
│   - Check/unlock achievements                           │
│   - Queue background jobs (emails)                      │
└──────────────────────────────────────────────────────────┘
                         ↓
┌──────────────────────────────────────────────────────────┐
│ 4. REPOSITORY LAYER (Data access)                       │
├──────────────────────────────────────────────────────────┤
│ SQLAlchemy ORM:                                          │
│   - Build queries with filters                          │
│   - Execute async database operations                   │
│   - Handle relationships (joins, eager loading)         │
│   - Transaction management                              │
│                                                           │
│ Database Session:                                        │
│   - Connection pooling                                  │
│   - Async context manager                               │
│   - Auto-commit on success                              │
│   - Auto-rollback on exception                          │
└──────────────────────────────────────────────────────────┘
                         ↓
┌──────────────────────────────────────────────────────────┐
│ 5. DATABASE (PostgreSQL 15+)                            │
├──────────────────────────────────────────────────────────┤
│ Storage:                                                 │
│   - Relational tables with foreign keys                │
│   - UUID primary keys                                   │
│   - Timestamp fields with timezone                      │
│   - JSONB for flexible data (achievement criteria)      │
│                                                           │
│ Constraints:                                             │
│   - Unique constraints (email)                          │
│   - Foreign key constraints (referential integrity)     │
│   - Check constraints (status enums)                    │
│   - NOT NULL constraints                                │
│                                                           │
│ Indexes:                                                 │
│   - Primary keys (UUID)                                 │
│   - Foreign keys (user_id, quest_id, etc.)              │
│   - Query optimization (email, status, etc.)            │
└──────────────────────────────────────────────────────────┘
```

---

## Data Output

### 1. API Response Format
```json
{
  "id": "uuid",
  "field1": "value",
  "field2": 123,
  "nested_object": {
    "key": "value"
  },
  "array_field": [...]
}
```

**Error Response Format:**
```json
{
  "detail": "Error message",
  "error_code": "VALIDATION_ERROR",
  "field_errors": {
    "email": ["Invalid email format"]
  }
}
```

### 2. Frontend Consumption
```
API Response
   ↓
React Query Cache Update
   ↓
Component Re-render
   ↓
UI Update (user sees changes)
```

**Optimistic Updates:**
```
User Action (e.g., click Accept Quest)
   ↓
Frontend immediately updates UI (optimistic)
   ↓
API Request sent in background
   ↓
If success: keep optimistic update
If error: rollback UI + show error
```

### 3. Real-time Updates (V1 - Polling)
```
Notification Polling Loop (every 30 seconds)
   ↓
GET /api/v1/notifications?unread_only=true
   ↓
If new notifications: update UI badge
   ↓
Wait 30 seconds, repeat
```

**V2 Plan: WebSockets**
```
WebSocket connection established
   ↓
Backend pushes notification events
   ↓
Frontend receives event immediately
   ↓
Update UI without polling
```

### 4. Email Notifications
```
Background Job Trigger
   (Quest completed, evidence reviewed, etc.)
   ↓
Task queued in Redis (ARQ)
   ↓
Worker picks up task
   ↓
[Email Service]
   - Check user email preferences
   - If email_enabled: send via Mailjet
   - Log email sent
   ↓
Mailjet API → User's inbox
```

### 5. Data Export (GDPR)
```
GET /api/v1/user/export
   ↓
[Export Service]
   - Query all user-related data:
     * User profile
     * UserQuests with quests
     * UserObjectives with objectives
     * UserAchievements with achievements
     * Notifications
     * PrivacySettings
     * EmailPreferences
   - Serialize to JSON
   ↓
[Response] Complete user data export
   ↓
Frontend downloads as JSON file
```

---

## Data Storage Locations

### PostgreSQL Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| **users** | User accounts | id, email, hashed_password, display_name, points |
| **quests** | Quest definitions | id, title, description, points, status, category_id |
| **user_quests** | User progress | user_id, quest_id, status, accepted_at, completed_at |
| **objectives** | Quest objectives | id, quest_id, title, depends_on_id |
| **user_objectives** | Objective progress | user_id, objective_id, status, evidence, feedback |
| **achievements** | Achievement definitions | id, name, criteria (JSONB) |
| **user_achievements** | Unlocked achievements | user_id, achievement_id, unlocked_at |
| **notifications** | In-app notifications | id, user_id, type, reference_id, read_at |
| **categories** | Quest categories | id, name, icon |
| **privacy_settings** | Privacy controls | user_id, profile_visible, leaderboard_visible |
| **email_preferences** | Email settings | user_id, weekly_progress_enabled |
| **user_streaks** | Activity tracking | user_id, current_streak, last_activity_date |

### Redis Storage

| Key Pattern | Purpose | TTL |
|-------------|---------|-----|
| `rate_limit:{user_id}:{endpoint}` | Rate limiting counters | 1 minute |
| `session:{token_id}` | Active sessions (optional) | Token expiry |
| `task:{task_id}` | Background job data | 1 hour after completion |

### LocalStorage (Frontend)

| Key | Purpose | Format |
|-----|---------|--------|
| `access_token` | JWT access token | String (JWT) |
| `refresh_token` | JWT refresh token | String (JWT) |
| `user` | Cached user data | JSON object |

---

## Data Consistency

### Transaction Boundaries

**Example: Quest Acceptance**
```python
async def accept_quest(user_id, quest_id):
    async with db.begin():  # Transaction starts
        # 1. Create UserQuest
        user_quest = UserQuest(...)
        db.add(user_quest)

        # 2. Create Notification
        notification = Notification(...)
        db.add(notification)

        # Transaction commits (all or nothing)
```

**Rollback on Error:**
- If any step fails, entire transaction rolls back
- Database remains consistent
- User sees error message

### Eventual Consistency

**Background Jobs:**
- Emails may be delayed (queued in Redis)
- Not critical path for user experience
- Retries on failure

---

## Performance Considerations

### Database Query Optimization

1. **Eager Loading** (avoid N+1 queries)
```python
# Bad: N+1 queries
quests = await session.execute(select(Quest))
for quest in quests:
    objectives = await session.execute(
        select(Objective).where(Objective.quest_id == quest.id)
    )

# Good: Single query with join
quests = await session.execute(
    select(Quest)
    .options(selectinload(Quest.objectives))
)
```

2. **Pagination**
```python
# Always paginate large collections
query = select(Quest).limit(20).offset(page * 20)
```

3. **Indexes**
```python
# Foreign keys auto-indexed
# Additional indexes for common queries
Index('ix_user_quests_status', UserQuest.status)
Index('ix_quests_category', Quest.category_id, Quest.status)
```

### Caching Strategy (V2)

**Redis Cache:**
```
GET /api/v1/quests → Check Redis cache
   ↓
If cache hit: return cached response
If cache miss:
   ↓ Query database
   ↓ Store in cache (TTL: 5 minutes)
   ↓ Return response
```

---

## Security Data Flow

### Authentication Flow
```
1. User submits credentials
   ↓
2. Backend verifies password (bcrypt)
   ↓
3. Generate JWT with payload:
   {
     "user_id": "uuid",
     "email": "user@example.com",
     "exp": timestamp + 30 minutes
   }
   ↓
4. Sign JWT with secret key (HS256)
   ↓
5. Return token to frontend
   ↓
6. Frontend includes in Authorization header:
   "Bearer {token}"
   ↓
7. Backend verifies signature on each request
   ↓
8. Extract user_id from verified token
```

### Authorization Flow
```
Request reaches endpoint
   ↓
Auth middleware verifies JWT → user_id
   ↓
Service layer checks permissions:
   - Role check (is user a GM?)
   - Resource ownership (does user own this quest progress?)
   ↓
If authorized: proceed
If not: return 403 Forbidden
```

---

**Data Flow Status:** ✅ Approved
**Next:** See API_SPEC.md for endpoint details
