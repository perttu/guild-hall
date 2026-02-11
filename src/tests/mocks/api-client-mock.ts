/**
 * API Client Mock Utility
 *
 * Provides axios-mock-adapter instance for mocking API responses in tests.
 * Use this instead of mocking Supabase client.
 */

import MockAdapter from 'axios-mock-adapter'
import { apiClient } from '@/services/api-client'

/**
 * Create a new MockAdapter instance for API client
 *
 * Usage in tests:
 * ```ts
 * import { createApiMock } from '@/tests/mocks/api-client-mock'
 *
 * let apiMock: MockAdapter
 *
 * beforeEach(() => {
 *   apiMock = createApiMock()
 *   // Setup mocks
 *   apiMock.onGet('/quests').reply(200, mockQuests)
 * })
 *
 * afterEach(() => {
 *   apiMock.reset()
 * })
 * ```
 */
export function createApiMock(): MockAdapter {
  return new MockAdapter(apiClient)
}

/**
 * Create a mock for localStorage
 * Call this in beforeEach to ensure localStorage is mocked
 */
export function mockLocalStorage() {
  const store: Record<string, string> = {}

  const localStorageMock = {
    getItem: (key: string) => store[key] || null,
    setItem: (key: string, value: string) => {
      store[key] = value
    },
    removeItem: (key: string) => {
      delete store[key]
    },
    clear: () => {
      Object.keys(store).forEach((key) => delete store[key])
    },
    key: (index: number) => {
      const keys = Object.keys(store)
      return keys[index] || null
    },
    get length() {
      return Object.keys(store).length
    },
  }

  global.localStorage = localStorageMock as Storage
  if (typeof global.window === 'undefined') {
    global.window = {} as Window & typeof globalThis
  }

  return localStorageMock
}

/**
 * Set mock authentication tokens in localStorage
 */
export function setMockTokens(accessToken: string = 'mock-access-token', refreshToken: string = 'mock-refresh-token') {
  if (typeof window !== 'undefined' || global.localStorage) {
    localStorage.setItem('access_token', accessToken)
    localStorage.setItem('refresh_token', refreshToken)
  }
}

/**
 * Clear mock authentication tokens
 */
export function clearMockTokens() {
  if (typeof window !== 'undefined' || global.localStorage) {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }
}
