## Socratic Analysis: US-014 - Quest Acceptance Endpoint

### 1. Preconditions
**What must already be running or configured for this code to work?**
- **Database**: Remote Supabase with tables: `quests`, `users`, `user_quests`, `notifications`, `categories`, `objectives`
- **Services**: FastAPI backend running on port 8001
- **Authentication**: JWT token infrastructure (ANTHROPIC_API_KEY or similar for token generation)
- **Data requirements**:
  - At least one User record with valid UUID
  - At least one published Quest record with status='published'
  - Quest must have valid category_id and objectives (optional but recommended)
- **Environment**: `SUPABASE_URL`, `SUPABASE_KEY`, database connection string configured

### 2. Failure Illusions (False-Green Risks)
**How could this code appear to work while actually being broken?**

1. **Race Condition False-Green**: Two concurrent requests accept the same quest. First passes duplicate check, second also passes before first commits. Both create UserQuest records. Tests pass in sequential execution but fail in production under load.
   - **Detection**: Parallel acceptance tests, load testing, database constraint violation monitoring
   - **Actual mitigation**: Composite primary key on (user_id, quest_id) prevents duplicates at DB level

2. **Timezone Illusion**: acceptance_deadline stored as naive datetime (no timezone). Comparison with timezone-aware `now(UTC)` treats naive as local time, not UTC. Quest appears acceptable in PST but should be expired in UTC. Test passes with fresh data but fails across timezones.
   - **Detection**: Cross-timezone test, store quest with naive deadline 23:00 UTC yesterday, run test from PST-8 timezone
   - **Actual mitigation**: Code handles both naive and aware datetimes, assumes naive = UTC

3. **Notification Silent Failure**: Notification creation raises exception after UserQuest is created. Transaction rollback fails. UserQuest persists in DB but notification is lost. API returns 500. Tests mock db.commit() and never verify rollback behavior.
   - **Detection**: Integration test that verifies both UserQuest AND Notification in DB after acceptance
   - **Actual mitigation**: Both operations in same transaction, commit happens once at end

4. **Stale Quest Data**: Quest status changed to 'archived' between duplicate check and UserQuest creation. User accepts archived quest. Test uses fresh quest and never simulates concurrent modification.
   - **Detection**: Test with concurrent quest status update, SERIALIZABLE isolation level test
   - **Mitigation**: Single SELECT query loads quest, status validated before any writes

5. **Default Deadline Bug**: Quest has completion_days=NULL. Code defaults to 30 days. Tests only verify quests with explicit completion_days. Production has many NULL quests, acceptance works but deadline calculation is untested.
   - **Detection**: Test with quest where completion_days is NULL
   - **Actual implementation**: Lines 329-333 handle NULL case explicitly

### 3. Observable Proof
**What concrete signals prove this feature works?**

1. **API Response Contract**:
   - HTTP 200 status code
   - Response body contains: `user_id`, `quest_id`, `status="accepted"`, `accepted_at` (ISO timestamp), `deadline` (ISO timestamp)
   - Embedded `quest` object with all fields (title, description, points, difficulty, category, objectives)
   - Deadline = accepted_at + quest.completion_days (verify calculation)

2. **Database State Changes**:
   - New row in `user_quests` table: (user_id, quest_id, status='accepted', accepted_at, deadline)
   - New row in `notifications` table: (user_id, type='quest_accepted', reference_id=quest_id, message contains quest title)
   - Query count: SELECT (quest) + SELECT (existing UserQuest) + INSERT (UserQuest) + INSERT (Notification) + COMMIT

3. **Error Responses** (negative proofs):
   - 404 for non-existent quest_id
   - 400 with "already accepted" for duplicate acceptance
   - 400 with "deadline has passed" for expired acceptance_deadline
   - 400 with "not available" for non-published quest
   - 401 for missing/invalid JWT token

4. **Idempotency Violation**: Second acceptance returns 400 (not 200), proving duplicate detection works

### 4. Negative Case
**How should the system behave when this feature is missing or broken?**

**If endpoint doesn't exist:**
- HTTP 404 "Not Found" on POST /api/v1/quests/{quest_id}/accept
- No UserQuest records created
- No notifications sent
- Users cannot accept quests via API (frontend shows "Service unavailable")

**If business logic broken (e.g., duplicate check removed):**
- Same user can accept quest multiple times
- Multiple UserQuest rows with same (user_id, quest_id)
- Multiple notifications created
- Database constraint violation (if composite PK exists) → HTTP 500
- User dashboard shows duplicate accepted quests

**If notification creation broken:**
- UserQuest created successfully
- No notification in notifications table
- User doesn't receive in-app notification
- API still returns 200 (silent failure unless transaction rollback)

**If deadline calculation broken:**
- Deadline not calculated (NULL or invalid timestamp)
- Frontend cannot display completion deadline
- Users don't know when quest expires

### 5. Minimal Contract
**Which interfaces/endpoints/types does this code rely on?**

**Database Schema Contracts:**
```python
Quest: id (UUID), status (enum), acceptance_deadline (datetime?), completion_days (int?), title, description, points, difficulty, category_id
UserQuest: user_id (UUID, FK), quest_id (UUID, FK), status (enum), accepted_at (datetime), deadline (datetime)
Notification: user_id (UUID, FK), type (enum), message (text), reference_id (UUID?)
User: id (UUID), email, hashed_password, display_name, role
Category: id (UUID), name, icon
Objective: id (UUID), quest_id (FK), title, description, evidence_required, evidence_type, depends_on_id, order
```

**Composite Primary Key Assumption:**
- UserQuest table has PRIMARY KEY (user_id, quest_id) or UNIQUE constraint
- If not, duplicate acceptances possible despite application-level check

**Pydantic Schema Contracts:**
```python
UserQuestResponse: user_id, quest_id, status, accepted_at, deadline, quest (QuestDetailResponse)
QuestDetailResponse: id, title, description, points, difficulty, status, category, objectives, acceptance_deadline, completion_days
```

**Authentication Contract:**
- `get_current_user()` dependency returns valid user_id (str UUID)
- JWT token valid and not expired
- User exists in database (no orphan user_id)

**SQLAlchemy ORM Contracts:**
- `selectinload(Quest.category)` and `selectinload(Quest.objectives)` work (relationships defined)
- `db.commit()` is atomic (both UserQuest and Notification committed or both rolled back)
- `db.refresh(user_quest)` populates auto-generated fields (created_at, updated_at if any)

**Datetime Assumptions:**
- Database stores datetime as timezone-aware (PostgreSQL timestamptz)
- Python `datetime.now(UTC)` returns timezone-aware datetime
- acceptance_deadline comparison handles both naive and aware datetimes (lines 297-310)

**HTTP Status Code Contract:**
- 200: Success
- 400: Client error (business rule violation)
- 401: Unauthenticated
- 404: Resource not found
- 500: Server error (unhandled exception, transaction failure)

---

**Critical Dependencies:**
1. Database composite key constraint (prevents race condition duplicates)
2. Transaction atomicity (ensures UserQuest and Notification created together)
3. Timezone-aware datetime handling (prevents cross-timezone bugs)
4. JWT authentication (ensures user_id is valid)
5. SQLAlchemy relationship definitions (enables selectinload)

**Assumptions that could break:**
- UserQuest table lacks composite key → duplicates possible
- Database doesn't support transactions → orphan records
- acceptance_deadline stored in local time, not UTC → timezone bugs
- Quest or User deleted between validation and commit → foreign key violation
