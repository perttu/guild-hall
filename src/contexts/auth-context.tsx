'use client'

import { createContext, useContext, useEffect, useState, useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { User, Session } from '@/lib/types/auth'
import { getAccessToken, getRefreshToken, clearTokens } from '@/services/api-client'
import { isTokenExpired, getTokenExpiration, decodeJwt } from '@/lib/auth/jwt-utils'

interface AuthContextType {
  user: User | null
  session: Session | null
  isLoading: boolean
  refreshAuth: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [session, setSession] = useState<Session | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const queryClient = useQueryClient()

  /**
   * Refresh tokens using the backend refresh endpoint
   */
  const refreshTokens = useCallback(async (): Promise<boolean> => {
    const refreshToken = getRefreshToken()
    if (!refreshToken) {
      clearTokens()
      setUser(null)
      setSession(null)
      return false
    }

    try {
      // Call the backend refresh endpoint via API client
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001/api/v1'}/auth/refresh`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })

      if (!response.ok) {
        throw new Error('Token refresh failed')
      }

      const data = await response.json()
      const { access_token, refresh_token: new_refresh_token } = data

      // Update tokens in localStorage
      if (typeof window !== 'undefined') {
        localStorage.setItem('access_token', access_token)
        if (new_refresh_token) {
          localStorage.setItem('refresh_token', new_refresh_token)
        }
      }

      return true
    } catch (error) {
      // Refresh failed - clear tokens and log out
      clearTokens()
      setUser(null)
      setSession(null)
      return false
    }
  }, [])

  /**
   * Load user from JWT token
   */
  const loadUserFromToken = useCallback(async () => {
    const accessToken = getAccessToken()
    const refreshToken = getRefreshToken()

    if (!accessToken || !refreshToken) {
      setUser(null)
      setSession(null)
      setIsLoading(false)
      return
    }

    // Check if token is expired
    if (isTokenExpired(accessToken)) {
      // Attempt to refresh the token
      const refreshed = await refreshTokens()
      if (!refreshed) {
        // Refresh failed - user is logged out
        setIsLoading(false)
        return
      }
      // Refresh succeeded - reload with new token
      const newAccessToken = getAccessToken()
      if (!newAccessToken) {
        setUser(null)
        setSession(null)
        setIsLoading(false)
        return
      }
      // Decode the new token
      const payload = decodeJwt(newAccessToken)
      if (!payload) {
        clearTokens()
        setUser(null)
        setSession(null)
        setIsLoading(false)
        return
      }

      // Construct user and session with new token
      const userData: User = {
        id: payload.sub,
        email: payload.email,
        display_name: (payload.display_name as string) || null,
        roles: (payload.roles as string[]) || [],
        created_at: (payload.created_at as string) || new Date().toISOString(),
        updated_at: (payload.updated_at as string) || new Date().toISOString(),
      }

      const sessionData: Session = {
        access_token: newAccessToken,
        refresh_token: getRefreshToken() || refreshToken,
        token_type: 'bearer',
        expires_at: payload.exp,
        user: userData,
      }

      setUser(userData)
      setSession(sessionData)
      setIsLoading(false)
      return
    }

    // Decode token to get user info
    const payload = decodeJwt(accessToken)
    if (!payload) {
      clearTokens()
      setUser(null)
      setSession(null)
      setIsLoading(false)
      return
    }

    // Construct user object from JWT payload
    const userData: User = {
      id: payload.sub,
      email: payload.email,
      display_name: (payload.display_name as string) || null,
      roles: (payload.roles as string[]) || [],
      created_at: (payload.created_at as string) || new Date().toISOString(),
      updated_at: (payload.updated_at as string) || new Date().toISOString(),
    }

    // Construct session object
    const sessionData: Session = {
      access_token: accessToken,
      refresh_token: refreshToken,
      token_type: 'bearer',
      expires_at: payload.exp,
      user: userData,
    }

    setUser(userData)
    setSession(sessionData)
    setIsLoading(false)
  }, [refreshTokens])

  /**
   * Refresh authentication state
   */
  const refreshAuth = useCallback(async () => {
    loadUserFromToken()
    // Invalidate React Query caches when auth state changes
    queryClient.invalidateQueries({ queryKey: ['user'] })
    queryClient.invalidateQueries({ queryKey: ['session'] })
    queryClient.invalidateQueries({ queryKey: ['isGM'] })
    queryClient.invalidateQueries({ queryKey: ['userProfile'] })
  }, [loadUserFromToken, queryClient])

  useEffect(() => {
    // Load user on mount
    loadUserFromToken()

    // Set up storage event listener for cross-tab synchronization
    const handleStorageChange = (e: StorageEvent) => {
      if (e.key === 'access_token' || e.key === 'refresh_token') {
        loadUserFromToken()
      }
    }

    window.addEventListener('storage', handleStorageChange)

    // Set up periodic token expiration check
    const interval = setInterval(() => {
      const accessToken = getAccessToken()
      if (accessToken && isTokenExpired(accessToken)) {
        // Token expired, attempt refresh
        loadUserFromToken()
      }
    }, 60000) // Check every minute

    return () => {
      window.removeEventListener('storage', handleStorageChange)
      clearInterval(interval)
    }
  }, [loadUserFromToken])

  return (
    <AuthContext.Provider value={{ user, session, isLoading, refreshAuth }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}
