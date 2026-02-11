# US-016 API Verification - My Quests Endpoint

## Endpoint

```
GET /api/v1/user/quests
```

## Authentication

**Required:** Yes (JWT Bearer token)

```bash
Authorization: Bearer <jwt_token>
```

## Query Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| status | string | No | Filter by status: `accepted`, `in_progress`, `completed`, `abandoned` |

## Response Schema

```json
[
  {
    "user_id": "uuid",
    "quest_id": "uuid",
    "status": "accepted|in_progress|completed|abandoned",
    "accepted_at": "2026-02-11T10:30:00Z",
    "deadline": "2026-02-18T10:30:00Z",
    "quest": {
      "id": "uuid",
      "title": "Quest Title",
      "description": "Quest description",
      "points": 100,
      "difficulty": "easy|medium|hard",
      "status": "published",
      "category": {
        "id": "uuid",
        "name": "Category Name",
        "icon": "icon-name"
      },
      "objectives": [
        {
          "id": "uuid",
          "title": "Objective title",
          "description": "Objective description",
          "evidence_required": true,
          "evidence_type": "text|link|text_or_link|none",
          "depends_on_id": null,
          "order": 1
        }
      ],
      "acceptance_deadline": "2026-02-15T00:00:00Z",
      "completion_days": 7
    },
    "objectives_completed": 2,
    "objectives_total": 4,
    "completion_percentage": 50
  }
]
```

## Progress Calculation Logic

### objectives_completed
- Count of objectives with `status='approved'` in `user_objectives` table
- Only counts objectives that belong to this quest
- Requires join: `user_objectives.objective_id IN (quest.objectives)`

### objectives_total
- Total count of objectives associated with the quest
- Directly from `quest.objectives` relationship

### completion_percentage
- Formula: `(objectives_completed / objectives_total) * 100`
- Returns integer between 0-100
- **Special case:** Quest with 0 objectives returns 0% (not error or 100%)

## Sorting

Results are sorted by `accepted_at DESC` (most recent first)

## Example Requests

### Get all user's quests
```bash
curl -X GET "http://localhost:8001/api/v1/user/quests" \
  -H "Authorization: Bearer <token>"
```

### Get only completed quests
```bash
curl -X GET "http://localhost:8001/api/v1/user/quests?status=completed" \
  -H "Authorization: Bearer <token>"
```

### Get only accepted quests
```bash
curl -X GET "http://localhost:8001/api/v1/user/quests?status=accepted" \
  -H "Authorization: Bearer <token>"
```

## Response Examples

### New user (no quests)
```json
[]
```

### User with one accepted quest (0% progress)
```json
[
  {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "quest_id": "650e8400-e29b-41d4-a716-446655440001",
    "status": "accepted",
    "accepted_at": "2026-02-11T10:30:00Z",
    "deadline": "2026-02-18T10:30:00Z",
    "quest": {
      "id": "650e8400-e29b-41d4-a716-446655440001",
      "title": "Complete Backend API",
      "points": 100,
      "difficulty": "medium",
      "objectives": [...]
    },
    "objectives_completed": 0,
    "objectives_total": 5,
    "completion_percentage": 0
  }
]
```

### User with partial progress
```json
[
  {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "quest_id": "650e8400-e29b-41d4-a716-446655440001",
    "status": "in_progress",
    "accepted_at": "2026-02-10T14:00:00Z",
    "deadline": "2026-02-17T14:00:00Z",
    "quest": {...},
    "objectives_completed": 3,
    "objectives_total": 5,
    "completion_percentage": 60
  }
]
```

## Error Responses

### 401 Unauthorized
```json
{
  "detail": "Not authenticated"
}
```

### 422 Validation Error (invalid status)
```json
{
  "detail": [
    {
      "type": "string_pattern_mismatch",
      "loc": ["query", "status"],
      "msg": "String should match pattern '^(accepted|in_progress|completed|abandoned)$'",
      "input": "invalid_status"
    }
  ]
}
```

## Data Isolation

- Endpoint returns **only** the authenticated user's quests
- User A cannot see User B's quests
- User ID extracted from JWT token (`request.state.user_id`)
- Filter applied: `UserQuest.user_id == user_uuid`

## Test Coverage

9 integration tests covering:
1. ✅ Empty array for new user
2. ✅ Quest with 0% progress initially
3. ✅ Completion percentage calculation (50% example)
4. ✅ Quest with no objectives returns 0%
5. ✅ Status filter (completed)
6. ✅ Sorting by accepted_at DESC
7. ✅ Data isolation between users
8. ✅ 401 without authentication
9. ✅ 422 for invalid status filter

## Implementation Files

- Schema: `/code/backend/src/app/schemas/quest.py`
- Service: `/code/backend/src/app/services/quest.py`
- Endpoint: `/code/backend/src/app/api/v1/endpoints/user.py`
- Tests: `/code/backend/tests/integration/api/test_user.py`
