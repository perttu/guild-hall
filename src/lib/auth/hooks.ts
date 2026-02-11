'use client'

import { useQuery } from '@tanstack/react-query'
import { apiClient } from '@/services/api-client'
import { getAccessToken } from '@/services/api-client'
import { decodeJwt } from './jwt-utils'
import type { User } from '@/lib/types/auth'

/**
 * Query key for user data
 */
export const userQueryKey = ['user'] as const

/**
 * Query key for session data
 */
export const sessionQueryKey = ['session'] as const

/**
 * Query key for GM role check
 */
export const isGMQueryKey = (userId: string | undefined) => ['isGM', userId] as const

/**
 * Hook to get the current authenticated user
 * Uses React Query for caching and automatic refetching
 */
export function useUser() {
  return useQuery<User | null>({
    queryKey: userQueryKey,
    queryFn: async () => {
      const token = getAccessToken()
      if (!token) return null

      try {
        // Call backend API to get current user
        const response = await apiClient.get<User>('/auth/me')
        return response.data
      } catch (error) {
        console.error('Error fetching user:', error)
        return null
      }
    },
    staleTime: 5 * 60 * 1000, // Consider data stale after 5 minutes
    gcTime: 10 * 60 * 1000, // Keep in cache for 10 minutes
    retry: 1, // Only retry once on failure
  })
}

/**
 * Hook to get the current session
 * Uses React Query for caching and automatic refetching
 * Note: Returns minimal session info derived from JWT token
 */
export function useSession() {
  return useQuery({
    queryKey: sessionQueryKey,
    queryFn: async () => {
      const token = getAccessToken()
      if (!token) return null

      const payload = decodeJwt(token)
      if (!payload) return null

      return {
        access_token: token,
        token_type: 'bearer',
        expires_at: payload.exp,
      }
    },
    staleTime: 5 * 60 * 1000, // Consider data stale after 5 minutes
    gcTime: 10 * 60 * 1000, // Keep in cache for 10 minutes
  })
}

/**
 * Hook to check if the current user has GM (Game Master) or Admin role
 * Returns false if user is not authenticated or doesn't have the role
 */
export function useIsGM() {
  const { data: user } = useUser()

  return useQuery<boolean>({
    queryKey: isGMQueryKey(user?.id),
    queryFn: async () => {
      if (!user) return false

      // Check if user roles include 'gm' or 'admin'
      const hasGMRole = user.roles?.includes('gm') || user.roles?.includes('admin')
      return hasGMRole
    },
    enabled: !!user,
    staleTime: 5 * 60 * 1000, // Consider data stale after 5 minutes
    gcTime: 10 * 60 * 1000, // Keep in cache for 10 minutes
  })
}

/**
 * Hook to get user profile data from the backend API
 * Returns null if user is not authenticated
 */
export function useUserProfile() {
  const { data: user } = useUser()

  return useQuery({
    queryKey: ['userProfile', user?.id],
    queryFn: async () => {
      if (!user) return null

      try {
        // Call backend API to get user profile
        const response = await apiClient.get(`/users/${user.id}`)
        return response.data
      } catch (error) {
        console.error('Error fetching user profile:', error)
        return null
      }
    },
    enabled: !!user,
    staleTime: 5 * 60 * 1000,
    gcTime: 10 * 60 * 1000,
  })
}
