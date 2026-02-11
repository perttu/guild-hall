# API Client

Centralized API client for communicating with the Guild Hall FastAPI backend.

## Features

- ✅ Automatic JWT token injection from localStorage
- ✅ Automatic token refresh on 401 responses
- ✅ Request queuing during token refresh (prevents race conditions)
- ✅ Consistent error handling with ApiError format
- ✅ 30-second timeout
- ✅ TypeScript support

## Configuration

Set the backend API URL in your environment:

```bash
NEXT_PUBLIC_API_URL=http://localhost:8001/api/v1
```

If not set, defaults to `http://localhost:8001/api/v1`.

## Usage

### Basic Requests

```typescript
import apiClient from '@/services/api-client'

// GET request
const response = await apiClient.get('/quests')
const quests = response.data.items

// POST request
const response = await apiClient.post('/quests/123/accept')
const userQuest = response.data

// PUT request
const response = await apiClient.put('/user/profile', {
  display_name: 'New Name'
})

// DELETE request
await apiClient.delete('/admin/categories/123')
```

### Error Handling

```typescript
import apiClient, { handleApiError, ApiError } from '@/services/api-client'

try {
  const response = await apiClient.post('/quests/123/complete')
  console.log('Quest completed!', response.data)
} catch (error) {
  const apiError: ApiError = handleApiError(error)

  console.error(`Error ${apiError.status}: ${apiError.message}`)

  // Handle specific status codes
  if (apiError.status === 401) {
    // Redirect to login
  } else if (apiError.status === 403) {
    // Show permission denied message
  } else if (apiError.status === 400) {
    // Show validation errors
    console.error('Details:', apiError.details)
  }
}
```

### Token Management

```typescript
import { setTokens, clearTokens, getAccessToken, getRefreshToken } from '@/services/api-client'

// After login
const { access_token, refresh_token } = loginResponse.data
setTokens(access_token, refresh_token)

// Check if user is authenticated
const isAuthenticated = getAccessToken() !== null

// Logout
clearTokens()
```

## How It Works

### Request Interceptor

Before every request:
1. Checks for `access_token` in localStorage
2. If found, adds `Authorization: Bearer {token}` header
3. If not found, request proceeds without auth (for public endpoints)

### Response Interceptor (Token Refresh)

When a 401 response is received:
1. Extracts `refresh_token` from localStorage
2. Calls `POST /auth/refresh` with refresh token
3. Updates localStorage with new `access_token` and `refresh_token`
4. Retries the original request with new token
5. Returns the retry response

**Race Condition Prevention:**
- If multiple requests receive 401 simultaneously, only ONE refresh call is made
- Other requests are queued and automatically retried once refresh completes
- If refresh fails, all queued requests are rejected

### Error Format

All errors are normalized to:

```typescript
interface ApiError {
  message: string  // Human-readable error message
  status: number   // HTTP status code (or 500 for network errors)
  details?: unknown // Optional raw error details from backend
}
```

## API Contract

The client expects the backend to follow these contracts:

### Authentication Endpoints

**POST /api/v1/auth/login**
```typescript
Request: { email: string, password: string }
Response: {
  access_token: string
  refresh_token: string
  token_type: "bearer"
  user: { ... }
}
```

**POST /api/v1/auth/refresh**
```typescript
Request: { refresh_token: string }
Response: {
  access_token: string
  refresh_token: string
  token_type: "bearer"
}
```

### Protected Endpoints

All protected endpoints expect:
```
Authorization: Bearer {access_token}
```

Returns 401 if token is missing, invalid, or expired.

## Testing

See `__tests__/api-client.test.ts` for comprehensive test coverage including:
- Token injection
- Token refresh flow
- Error handling
- Race condition prevention
- Helper functions

Run tests:
```bash
npm test -- src/services/__tests__/api-client.test.ts
```

## Troubleshooting

### Infinite refresh loop
- Make sure `/auth/refresh` endpoint doesn't return 401 when refresh token is valid
- The client prevents infinite loops by not retrying the refresh endpoint itself

### Tokens not persisting
- Ensure you're calling `setTokens()` after successful login
- Check that localStorage is available (not in SSR context)

### CORS errors
- Ensure backend allows requests from your frontend origin
- Check that backend includes proper CORS headers

### Timeout errors
- Default timeout is 30 seconds
- Adjust if needed for slow network or large uploads

## SSR Considerations

The client checks `typeof window !== 'undefined'` before accessing localStorage.

For Next.js server-side rendering:
- Token injection is skipped on server
- Use server-side auth methods for SSR pages
- Client-side hydration will work normally
