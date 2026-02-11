/**
 * API Client for Guild Hall Backend
 *
 * Centralized axios instance with:
 * - Automatic JWT token injection from localStorage
 * - Token refresh on 401 responses
 * - Consistent error handling
 * - 30-second timeout
 */

import axios, { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios'

// API base URL from environment or default
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001/api/v1'

// Timeout in milliseconds (30 seconds)
const REQUEST_TIMEOUT = 30000

// Token storage keys
const ACCESS_TOKEN_KEY = 'access_token'
const REFRESH_TOKEN_KEY = 'refresh_token'

// Flag to prevent infinite refresh loops
let isRefreshing = false
let failedQueue: Array<{
  resolve: (value?: unknown) => void
  reject: (reason?: unknown) => void
}> = []

const processQueue = (error: Error | null, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error)
    } else {
      prom.resolve(token)
    }
  })

  failedQueue = []
}

/**
 * Create axios instance with base configuration
 */
export const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: REQUEST_TIMEOUT,
  headers: {
    'Content-Type': 'application/json',
  },
})

/**
 * Request Interceptor: Add Authorization header with Bearer token
 */
apiClient.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // Get access token from localStorage (only in browser)
    if (typeof window !== 'undefined') {
      const token = localStorage.getItem(ACCESS_TOKEN_KEY)
      if (token && config.headers) {
        config.headers.Authorization = `Bearer ${token}`
      }
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

/**
 * Response Interceptor: Handle 401 errors and refresh tokens
 */
apiClient.interceptors.response.use(
  (response) => {
    // Success response - pass through
    return response
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean
    }

    // If error is 401 and we haven't retried yet
    if (error.response?.status === 401 && !originalRequest._retry) {
      // Prevent refresh endpoint itself from triggering refresh
      if (originalRequest.url?.includes('/auth/refresh')) {
        // Refresh failed - clear tokens and reject
        if (typeof window !== 'undefined') {
          localStorage.removeItem(ACCESS_TOKEN_KEY)
          localStorage.removeItem(REFRESH_TOKEN_KEY)
        }
        return Promise.reject(error)
      }

      if (isRefreshing) {
        // If already refreshing, queue this request
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject })
        })
          .then((token) => {
            if (originalRequest.headers) {
              originalRequest.headers.Authorization = `Bearer ${token}`
            }
            return apiClient(originalRequest)
          })
          .catch((err) => {
            return Promise.reject(err)
          })
      }

      originalRequest._retry = true
      isRefreshing = true

      // Attempt token refresh
      const refreshToken =
        typeof window !== 'undefined' ? localStorage.getItem(REFRESH_TOKEN_KEY) : null

      if (!refreshToken) {
        // No refresh token available - clear and reject
        if (typeof window !== 'undefined') {
          localStorage.removeItem(ACCESS_TOKEN_KEY)
          localStorage.removeItem(REFRESH_TOKEN_KEY)
        }
        isRefreshing = false
        return Promise.reject(error)
      }

      try {
        // Call refresh endpoint
        const response = await axios.post(
          `${API_BASE_URL}/auth/refresh`,
          { refresh_token: refreshToken },
          {
            headers: { 'Content-Type': 'application/json' },
            timeout: REQUEST_TIMEOUT,
          }
        )

        const { access_token, refresh_token } = response.data

        // Update tokens in localStorage
        if (typeof window !== 'undefined') {
          localStorage.setItem(ACCESS_TOKEN_KEY, access_token)
          if (refresh_token) {
            localStorage.setItem(REFRESH_TOKEN_KEY, refresh_token)
          }
        }

        // Update the authorization header
        if (originalRequest.headers) {
          originalRequest.headers.Authorization = `Bearer ${access_token}`
        }

        // Process queued requests
        processQueue(null, access_token)
        isRefreshing = false

        // Retry the original request with new token
        return apiClient(originalRequest)
      } catch (refreshError) {
        // Refresh failed - clear tokens and reject all queued requests
        processQueue(refreshError as Error, null)
        isRefreshing = false

        if (typeof window !== 'undefined') {
          localStorage.removeItem(ACCESS_TOKEN_KEY)
          localStorage.removeItem(REFRESH_TOKEN_KEY)
        }

        return Promise.reject(refreshError)
      }
    }

    // Not a 401 or already retried - pass through error
    return Promise.reject(error)
  }
)

/**
 * Error Response Type
 */
export interface ApiError {
  message: string
  status: number
  details?: unknown
}

/**
 * Consistent error handling wrapper
 * Converts axios errors to standardized ApiError format
 */
export const handleApiError = (error: unknown): ApiError => {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string; message?: string }>

    // Extract error message from response
    const message =
      axiosError.response?.data?.detail ||
      axiosError.response?.data?.message ||
      axiosError.message ||
      'An unexpected error occurred'

    return {
      message,
      status: axiosError.response?.status || 500,
      details: axiosError.response?.data,
    }
  }

  // Non-axios error
  if (error instanceof Error) {
    return {
      message: error.message,
      status: 500,
    }
  }

  // Unknown error type
  return {
    message: 'An unexpected error occurred',
    status: 500,
  }
}

/**
 * Helper: Get current access token from localStorage
 */
export const getAccessToken = (): string | null => {
  if (typeof window === 'undefined') return null
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

/**
 * Helper: Get current refresh token from localStorage
 */
export const getRefreshToken = (): string | null => {
  if (typeof window === 'undefined') return null
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

/**
 * Helper: Set tokens in localStorage
 */
export const setTokens = (accessToken: string, refreshToken?: string): void => {
  if (typeof window === 'undefined') return
  localStorage.setItem(ACCESS_TOKEN_KEY, accessToken)
  if (refreshToken) {
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken)
  }
}

/**
 * Helper: Clear tokens from localStorage
 */
export const clearTokens = (): void => {
  if (typeof window === 'undefined') return
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
}

export default apiClient
