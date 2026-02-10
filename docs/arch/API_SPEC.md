# API Specification - Guild Hall Refactoring

**Project:** Guild Hall
**API Version:** v1
**Base URL:** http://localhost:8001/api/v1
**Status:** Approved
**Last Updated:** 2026-02-10

---

## API Design Principles

- **RESTful:** Standard HTTP methods (GET, POST, PUT, DELETE)
- **Versioned:** `/api/v1` prefix for future compatibility
- **JSON:** All requests and responses use JSON
- **Stateless:** JWT authentication (no server-side sessions)
- **Consistent:** Standard error format across all endpoints

---

## Authentication

### Register
```
POST /api/v1/auth/register
Content-Type: application/json

Request:
{
  "email": "user@example.com",
  "password": "password123",
  "display_name": "John Doe"
}

Response: 201 Created
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "display_name": "John Doe",
    "points": 0
  }
}

Errors:
400 Bad Request - Email already registered
422 Validation Error - Invalid email/password format
```

### Login
```
POST /api/v1/auth/login
Content-Type: application/json

Request:
{
  "email": "user@example.com",
  "password": "password123"
}

Response: 200 OK
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "user": { ... }
}

Errors:
401 Unauthorized - Invalid credentials
```

### Refresh Token
```
POST /api/v1/auth/refresh
Content-Type: application/json

Request:
{
  "refresh_token": "eyJ..."
}

Response: 200 OK
{
  "access_token": "eyJ...",
  "token_type": "bearer"
}

Errors:
401 Unauthorized - Invalid or expired refresh token
```

---

## Quests

### List Quests
```
GET /api/v1/quests?category_id={uuid}&difficulty={easy|medium|hard}&search={query}&limit={20}&offset={0}

Headers:
Authorization: Bearer {token} (optional - shows more details if authenticated)

Response: 200 OK
{
  "items": [
    {
      "id": "uuid",
      "title": "Learn Python Basics",
      "description": "Master the fundamentals of Python programming",
      "points": 100,
      "difficulty": "easy",
      "status": "published",
      "category": {
        "id": "uuid",
        "name": "Programming",
        "icon": "code"
      },
      "objectives_count": 5,
      "acceptance_deadline": "2026-03-01T00:00:00Z",
      "completion_days": 14
    }
  ],
  "total": 42,
  "limit": 20,
  "offset": 0
}
```

### Get Quest Details
```
GET /api/v1/quests/{quest_id}

Headers:
Authorization: Bearer {token} (optional)

Response: 200 OK
{
  "id": "uuid",
  "title": "Learn Python Basics",
  "description": "...",
  "points": 100,
  "difficulty": "easy",
  "status": "published",
  "category": { ... },
  "objectives": [
    {
      "id": "uuid",
      "title": "Install Python",
      "description": "Download and install Python 3.11+",
      "evidence_required": true,
      "evidence_type": "text",
      "depends_on_id": null,
      "order": 1
    },
    {
      "id": "uuid",
      "title": "Write Hello World",
      "description": "Create your first Python script",
      "evidence_required": true,
      "evidence_type": "link",
      "depends_on_id": "uuid-of-previous",
      "order": 2
    }
  ],
  "acceptance_deadline": "2026-03-01T00:00:00Z",
  "completion_days": 14
}

Errors:
404 Not Found - Quest doesn't exist
403 Forbidden - Quest is draft (not published)
```

### Accept Quest
```
POST /api/v1/quests/{quest_id}/accept

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "id": "composite-key",
  "user_id": "uuid",
  "quest_id": "uuid",
  "status": "accepted",
  "accepted_at": "2026-02-10T12:00:00Z",
  "deadline": "2026-02-24T12:00:00Z",
  "quest": { ... }
}

Errors:
400 Bad Request - Quest already accepted
400 Bad Request - Acceptance deadline passed
401 Unauthorized - Not authenticated
404 Not Found - Quest doesn't exist
```

### Complete Quest
```
POST /api/v1/user/quests/{quest_id}/complete

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "user_quest": { ... },
  "points_earned": 100,
  "achievements_unlocked": [
    {
      "id": "uuid",
      "name": "First Quest Complete",
      "description": "Complete your first quest"
    }
  ]
}

Errors:
400 Bad Request - Not all objectives completed
404 Not Found - Quest not accepted
```

---

## Objectives

### Get Quest Objectives with Progress
```
GET /api/v1/user/quests/{quest_id}/objectives

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "items": [
    {
      "objective": {
        "id": "uuid",
        "title": "Install Python",
        "description": "...",
        "evidence_required": true,
        "evidence_type": "text",
        "depends_on_id": null
      },
      "progress": {
        "user_id": "uuid",
        "objective_id": "uuid",
        "status": "completed",
        "evidence": "Installed Python 3.11.5",
        "submitted_at": "2026-02-10T12:00:00Z",
        "reviewed_at": "2026-02-10T13:00:00Z",
        "feedback": "Great work!"
      },
      "is_unlocked": true
    },
    {
      "objective": { ... },
      "progress": null,
      "is_unlocked": false  // Depends on previous objective
    }
  ]
}

Errors:
404 Not Found - Quest not accepted by user
```

### Submit Evidence
```
POST /api/v1/user/objectives/{objective_id}/submit

Headers:
Authorization: Bearer {token} (required)
Content-Type: application/json

Request:
{
  "evidence": "I installed Python 3.11.5 successfully"
}

Response: 200 OK
{
  "user_id": "uuid",
  "objective_id": "uuid",
  "status": "submitted",
  "evidence": "I installed Python 3.11.5 successfully",
  "submitted_at": "2026-02-10T12:00:00Z"
}

Errors:
400 Bad Request - Objective is locked (dependencies not met)
404 Not Found - Objective doesn't exist or quest not accepted
422 Validation Error - Evidence required but not provided
```

---

## Gamification

### Get Leaderboard
```
GET /api/v1/leaderboard?period={all_time|month|week}&limit={100}

Response: 200 OK
{
  "items": [
    {
      "rank": 1,
      "user": {
        "id": "uuid",
        "display_name": "John Doe",
        "avatar_url": "https://...",
        "points": 1250
      },
      "quests_completed": 12,
      "achievements_count": 8
    }
  ],
  "current_user_rank": 42,
  "total_users": 156
}
```

### Get User Achievements
```
GET /api/v1/user/achievements

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "items": [
    {
      "achievement": {
        "id": "uuid",
        "name": "First Quest",
        "description": "Complete your first quest",
        "badge_id": "uuid",
        "rarity": "common"
      },
      "unlocked_at": "2026-02-10T12:00:00Z"
    }
  ]
}
```

---

## GM Endpoints

### Create Quest (GM Only)
```
POST /api/v1/gm/quests

Headers:
Authorization: Bearer {token} (required, GM role)
Content-Type: application/json

Request:
{
  "title": "New Quest",
  "description": "...",
  "points": 100,
  "difficulty": "easy",
  "category_id": "uuid",
  "acceptance_deadline": "2026-03-01T00:00:00Z",
  "completion_days": 14,
  "objectives": [
    {
      "title": "Objective 1",
      "description": "...",
      "evidence_required": true,
      "evidence_type": "text",
      "depends_on_id": null
    }
  ]
}

Response: 201 Created
{
  "id": "uuid",
  "title": "New Quest",
  "status": "draft",
  ...
}

Errors:
403 Forbidden - User is not a GM
422 Validation Error - Invalid quest data
```

### Get Evidence Review Queue (GM Only)
```
GET /api/v1/gm/evidence/queue?quest_id={uuid}&user_id={uuid}

Headers:
Authorization: Bearer {token} (required, GM role)

Response: 200 OK
{
  "items": [
    {
      "user_objective": {
        "user_id": "uuid",
        "objective_id": "uuid",
        "status": "submitted",
        "evidence": "Evidence text",
        "submitted_at": "2026-02-10T12:00:00Z"
      },
      "user": {
        "id": "uuid",
        "display_name": "John Doe",
        "email": "john@example.com"
      },
      "objective": {
        "id": "uuid",
        "title": "Install Python",
        "quest_id": "uuid"
      },
      "quest": {
        "id": "uuid",
        "title": "Learn Python Basics"
      }
    }
  ]
}
```

### Approve Evidence (GM Only)
```
POST /api/v1/gm/evidence/{user_objective_id}/approve

Headers:
Authorization: Bearer {token} (required, GM role)
Content-Type: application/json

Request:
{
  "feedback": "Great work!"  // Optional
}

Response: 200 OK
{
  "user_objective": {
    "status": "completed",
    "reviewed_at": "2026-02-10T13:00:00Z",
    "feedback": "Great work!"
  },
  "unlocked_objectives": ["uuid"]  // Dependent objectives now unlocked
}
```

### Reject Evidence (GM Only)
```
POST /api/v1/gm/evidence/{user_objective_id}/reject

Headers:
Authorization: Bearer {token} (required, GM role)
Content-Type: application/json

Request:
{
  "feedback": "Please provide more detail about your installation process"
}

Response: 200 OK
{
  "user_objective": {
    "status": "rejected",
    "reviewed_at": "2026-02-10T13:00:00Z",
    "feedback": "Please provide more detail..."
  }
}

Errors:
400 Bad Request - Feedback is required for rejection
```

---

## User Management

### Get Profile
```
GET /api/v1/user/profile

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "id": "uuid",
  "email": "user@example.com",
  "display_name": "John Doe",
  "avatar_url": "https://...",
  "bio": "I love learning!",
  "points": 1250,
  "quests_completed": 12,
  "achievements_count": 8,
  "current_streak": 5,
  "skill_tier": {
    "name": "Journeyman",
    "min_points": 500,
    "icon": "star"
  }
}
```

### Update Profile
```
PUT /api/v1/user/profile

Headers:
Authorization: Bearer {token} (required)
Content-Type: application/json

Request:
{
  "display_name": "Jane Doe",
  "avatar_url": "https://...",
  "bio": "New bio"
}

Response: 200 OK
{
  "id": "uuid",
  "display_name": "Jane Doe",
  ...
}
```

### Export User Data (GDPR)
```
GET /api/v1/user/export

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "user": { ... },
  "quests": [ ... ],
  "objectives": [ ... ],
  "achievements": [ ... ],
  "notifications": [ ... ],
  "privacy_settings": { ... },
  "email_preferences": { ... },
  "exported_at": "2026-02-10T12:00:00Z"
}
```

---

## Notifications

### List Notifications
```
GET /api/v1/notifications?unread_only={true|false}&limit={20}&offset={0}

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "items": [
    {
      "id": "uuid",
      "type": "quest_accepted",
      "message": "You accepted 'Learn Python Basics'",
      "reference_id": "uuid",
      "read_at": null,
      "created_at": "2026-02-10T12:00:00Z"
    }
  ],
  "unread_count": 5
}
```

### Mark as Read
```
POST /api/v1/notifications/{notification_id}/read

Headers:
Authorization: Bearer {token} (required)

Response: 200 OK
{
  "id": "uuid",
  "read_at": "2026-02-10T12:30:00Z"
}
```

---

## Error Response Format

All errors follow this consistent format:

```json
{
  "detail": "Human-readable error message",
  "error_code": "ERROR_CODE_CONSTANT",
  "field_errors": {
    "field_name": ["Error message 1", "Error message 2"]
  }
}
```

**Common HTTP Status Codes:**
- `200 OK` - Success
- `201 Created` - Resource created
- `400 Bad Request` - Invalid request (business logic error)
- `401 Unauthorized` - Authentication required or failed
- `403 Forbidden` - Authenticated but not authorized
- `404 Not Found` - Resource doesn't exist
- `422 Unprocessable Entity` - Validation error
- `429 Too Many Requests` - Rate limit exceeded
- `500 Internal Server Error` - Server error

---

## Rate Limiting

| Endpoint Pattern | Rate Limit |
|------------------|------------|
| `/api/v1/auth/*` | 5 requests/minute per IP |
| `/api/v1/**` (all others) | 100 requests/minute per user |

**Rate Limit Headers:**
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1644508800
```

**Rate Limit Exceeded Response:**
```
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 60

{
  "detail": "Rate limit exceeded. Try again in 60 seconds",
  "error_code": "RATE_LIMIT_EXCEEDED"
}
```

---

## Pagination

All list endpoints support pagination:

**Query Parameters:**
- `limit` - Number of items per page (default: 20, max: 100)
- `offset` - Number of items to skip (default: 0)

**Response Format:**
```json
{
  "items": [ ... ],
  "total": 150,
  "limit": 20,
  "offset": 40
}
```

---

## OpenAPI Documentation

**Interactive Docs:**
- Swagger UI: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc
- OpenAPI JSON: http://localhost:8001/openapi.json

FastAPI auto-generates OpenAPI specification from Pydantic models and type hints.

---

**API Spec Status:** ✅ Approved
**Next:** Begin implementation following USER_STORIES.md
