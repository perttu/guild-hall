/**
 * API Client Tests
 *
 * Tests for the centralized API client functionality:
 * - Token injection
 * - Token refresh on 401
 * - Error handling
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import axios from 'axios'
import MockAdapter from 'axios-mock-adapter'
import apiClient, {
  handleApiError,
  setTokens,
  clearTokens,
  getAccessToken,
  getRefreshToken,
} from '../api-client'

describe('API Client', () => {
  let mock: MockAdapter

  beforeEach(() => {
    // Mock localStorage
    const localStorageMock = {
      getItem: vi.fn(),
      setItem: vi.fn(),
      removeItem: vi.fn(),
      clear: vi.fn(),
      key: vi.fn(),
      length: 0,
    }
    global.localStorage = localStorageMock as Storage
    global.window = {} as Window & typeof globalThis

    // Create axios mock adapter
    mock = new MockAdapter(apiClient)
  })

  afterEach(() => {
    mock.reset()
    vi.clearAllMocks()
  })

  describe('Request Interceptor', () => {
    it('should add Authorization header when token exists in localStorage', async () => {
      const token = 'test-access-token'
      vi.mocked(localStorage.getItem).mockReturnValue(token)

      mock.onGet('/test').reply((config) => {
        expect(config.headers?.Authorization).toBe(`Bearer ${token}`)
        return [200, { success: true }]
      })

      await apiClient.get('/test')
    })

    it('should not add Authorization header when no token exists', async () => {
      vi.mocked(localStorage.getItem).mockReturnValue(null)

      mock.onGet('/test').reply((config) => {
        expect(config.headers?.Authorization).toBeUndefined()
        return [200, { success: true }]
      })

      await apiClient.get('/test')
    })
  })

  describe('Response Interceptor - Token Refresh', () => {
    it('should attempt token refresh when receiving 401', async () => {
      const oldToken = 'old-access-token'
      const refreshToken = 'test-refresh-token'

      // Setup localStorage mocks to track interactions
      const getItemSpy = vi.mocked(localStorage.getItem).mockImplementation((key) => {
        if (key === 'access_token') return oldToken
        if (key === 'refresh_token') return refreshToken
        return null
      })

      // Create a separate mock for standalone axios used in refresh
      const axiosMock = new MockAdapter(axios)

      // First request fails with 401
      mock.onGet('/protected').reply(401, { detail: 'Token expired' })

      // Token refresh succeeds (using standalone axios)
      axiosMock.onPost(/.+\/auth\/refresh/).reply(200, {
        access_token: 'new-access-token',
        refresh_token: 'new-refresh-token',
      })

      try {
        await apiClient.get('/protected')
      } catch (error) {
        // Expect it to fail on retry since mock doesn't support retry properly
        // But we can verify the token refresh was attempted
      }

      // Verify refresh token was retrieved
      expect(getItemSpy).toHaveBeenCalledWith('refresh_token')

      // Verify new tokens were stored
      expect(localStorage.setItem).toHaveBeenCalledWith('access_token', 'new-access-token')
      expect(localStorage.setItem).toHaveBeenCalledWith('refresh_token', 'new-refresh-token')

      // Cleanup
      axiosMock.reset()
    })

    it('should clear tokens if refresh fails', async () => {
      const oldToken = 'old-access-token'
      const refreshToken = 'invalid-refresh-token'

      vi.mocked(localStorage.getItem).mockImplementation((key) => {
        if (key === 'access_token') return oldToken
        if (key === 'refresh_token') return refreshToken
        return null
      })

      // Create a separate mock for standalone axios used in refresh
      const axiosMock = new MockAdapter(axios)

      // First request fails with 401
      mock.onGet('/protected').replyOnce(401, { detail: 'Token expired' })

      // Token refresh fails (using standalone axios)
      axiosMock.onPost(/.+\/auth\/refresh/).reply(401, { detail: 'Invalid refresh token' })

      try {
        await apiClient.get('/protected')
        expect.fail('Should have thrown error')
      } catch (error) {
        expect(localStorage.removeItem).toHaveBeenCalledWith('access_token')
        expect(localStorage.removeItem).toHaveBeenCalledWith('refresh_token')
      }

      // Cleanup
      axiosMock.reset()
    })

    it('should not attempt refresh if no refresh token exists', async () => {
      const oldToken = 'old-access-token'

      vi.mocked(localStorage.getItem).mockImplementation((key) => {
        if (key === 'access_token') return oldToken
        if (key === 'refresh_token') return null
        return null
      })

      // First request fails with 401
      mock.onGet('/protected').replyOnce(401, { detail: 'Token expired' })

      try {
        await apiClient.get('/protected')
        expect.fail('Should have thrown error')
      } catch (error) {
        // Should not have called refresh endpoint
        expect(mock.history.post.length).toBe(0)
        expect(localStorage.removeItem).toHaveBeenCalledWith('access_token')
        expect(localStorage.removeItem).toHaveBeenCalledWith('refresh_token')
      }
    })
  })

  describe('Error Handling', () => {
    it('should convert axios error to ApiError format', () => {
      const axiosError = {
        isAxiosError: true,
        message: 'Request failed',
        response: {
          status: 400,
          data: { detail: 'Validation error' },
        },
      } as any

      const apiError = handleApiError(axiosError)

      expect(apiError).toEqual({
        message: 'Validation error',
        status: 400,
        details: { detail: 'Validation error' },
      })
    })

    it('should handle non-axios errors', () => {
      const error = new Error('Network error')
      const apiError = handleApiError(error)

      expect(apiError).toEqual({
        message: 'Network error',
        status: 500,
      })
    })

    it('should handle unknown errors', () => {
      const apiError = handleApiError('unknown')

      expect(apiError).toEqual({
        message: 'An unexpected error occurred',
        status: 500,
      })
    })
  })

  describe('Token Helpers', () => {
    it('should set tokens in localStorage', () => {
      setTokens('access-token', 'refresh-token')

      expect(localStorage.setItem).toHaveBeenCalledWith('access_token', 'access-token')
      expect(localStorage.setItem).toHaveBeenCalledWith('refresh_token', 'refresh-token')
    })

    it('should clear tokens from localStorage', () => {
      clearTokens()

      expect(localStorage.removeItem).toHaveBeenCalledWith('access_token')
      expect(localStorage.removeItem).toHaveBeenCalledWith('refresh_token')
    })

    it('should get access token from localStorage', () => {
      vi.mocked(localStorage.getItem).mockReturnValue('test-token')

      const token = getAccessToken()

      expect(token).toBe('test-token')
      expect(localStorage.getItem).toHaveBeenCalledWith('access_token')
    })

    it('should get refresh token from localStorage', () => {
      vi.mocked(localStorage.getItem).mockReturnValue('test-refresh')

      const token = getRefreshToken()

      expect(token).toBe('test-refresh')
      expect(localStorage.getItem).toHaveBeenCalledWith('refresh_token')
    })
  })

  describe('Configuration', () => {
    it('should have 30-second timeout configured', () => {
      expect(apiClient.defaults.timeout).toBe(30000)
    })

    it('should have correct base URL', () => {
      const expectedBaseURL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001/api/v1'
      expect(apiClient.defaults.baseURL).toBe(expectedBaseURL)
    })

    it('should have JSON content type header', () => {
      expect(apiClient.defaults.headers['Content-Type']).toBe('application/json')
    })
  })
})
