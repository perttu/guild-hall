import { vi } from 'vitest'
import type { User } from '@/lib/types/auth'

/**
 * Mock authenticated user
 */
export const mockAuthUser: User = {
  id: 'user-123',
  email: 'test@example.com',
  display_name: 'Test User',
  roles: ['user'],
  created_at: '2024-01-01T00:00:00.000Z',
  updated_at: '2024-01-01T00:00:00.000Z',
}

/**
 * Mock GM user
 */
export const mockGMUser: User = {
  id: 'gm-123',
  email: 'gm@example.com',
  display_name: 'Test GM',
  roles: ['user', 'gm'],
  created_at: '2024-01-01T00:00:00.000Z',
  updated_at: '2024-01-01T00:00:00.000Z',
}

/**
 * Mock admin user
 */
export const mockAdminUser: User = {
  id: 'admin-123',
  email: 'admin@example.com',
  display_name: 'Test Admin',
  roles: ['user', 'admin'],
  created_at: '2024-01-01T00:00:00.000Z',
  updated_at: '2024-01-01T00:00:00.000Z',
}

/**
 * Mock session tokens
 */
export const mockTokens = {
  access_token: 'mock-access-token',
  refresh_token: 'mock-refresh-token',
  token_type: 'bearer',
  expires_at: Math.floor(Date.now() / 1000) + 3600,
}

/**
 * Mock API client responses
 */
export const createMockApiResponses = (user: User = mockAuthUser) => ({
  '/auth/me': { data: user },
  '/auth/login': {
    data: {
      ...mockTokens,
      user,
    },
  },
  '/auth/register': {
    data: {
      ...mockTokens,
      user,
    },
  },
  '/auth/refresh': {
    data: mockTokens,
  },
})

/**
 * Setup mock for API client module
 * Call this in your test file before running tests
 */
export function setupApiClientMock(user: User = mockAuthUser) {
  const responses = createMockApiResponses(user)

  vi.mock('@/services/api-client', () => ({
    apiClient: {
      get: vi.fn((url: string) => {
        const response = responses[url as keyof typeof responses]
        if (response) {
          return Promise.resolve(response)
        }
        return Promise.reject(new Error(`No mock for ${url}`))
      }),
      post: vi.fn((url: string, data?: unknown) => {
        if (url === '/auth/login' || url === '/auth/register') {
          return Promise.resolve(responses[url as keyof typeof responses])
        }
        if (url === '/auth/refresh') {
          return Promise.resolve(responses[url as keyof typeof responses])
        }
        return Promise.reject(new Error(`No mock for POST ${url}`))
      }),
      put: vi.fn(),
      delete: vi.fn(),
      patch: vi.fn(),
    },
    getAccessToken: vi.fn(() => mockTokens.access_token),
    getRefreshToken: vi.fn(() => mockTokens.refresh_token),
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
    handleApiError: vi.fn((error) => ({
      message: error.message || 'An error occurred',
      status: 500,
    })),
  }))

  vi.mock('@/lib/auth/jwt-utils', () => ({
    decodeJwt: vi.fn(() => ({
      exp: Math.floor(Date.now() / 1000) + 3600,
      sub: user.id,
      email: user.email,
      roles: user.roles,
    })),
    isTokenExpired: vi.fn(() => false),
    getTokenExpiration: vi.fn(() => Date.now() + 3600000),
  }))
}
