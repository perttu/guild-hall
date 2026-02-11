'use client'

import { useQuery } from '@tanstack/react-query'
import apiClient, { handleApiError } from '@/services/api-client'

/**
 * Achievement type matching backend API response
 */
export interface Achievement {
  id: string
  name: string
  description: string | null
  badge_id: string | null // Backend field
  icon?: string // Compatibility alias for badge_id
  rarity: string
  points?: number
  created_at?: string // Optional for compatibility
}

/**
 * User achievement with unlock timestamp
 */
export interface UserAchievement extends Achievement {
  unlocked_at: string
}

/**
 * Achievement with earned status for the current user
 */
export interface UserAchievementWithDetails extends Achievement {
  description: string // Override to make non-nullable
  icon: string // Override to make non-nullable
  points: number // Override to make non-nullable
  earned: boolean
  earned_at: string | null
  created_at: string // Add created_at as required
}

/**
 * Backend API response format for user achievements
 */
interface UserAchievementResponse {
  id: string
  name: string
  description: string | null
  badge_id: string | null
  rarity: string
  unlocked_at: string
}

/**
 * Fetch user's unlocked achievements from backend API
 */
async function fetchUserAchievements(): Promise<UserAchievement[]> {
  try {
    const response = await apiClient.get<UserAchievementResponse[]>('/user/achievements')

    return response.data.map((achievement) => ({
      id: achievement.id,
      name: achievement.name,
      description: achievement.description,
      badge_id: achievement.badge_id,
      rarity: achievement.rarity,
      unlocked_at: achievement.unlocked_at,
    }))
  } catch (error) {
    const apiError = handleApiError(error)
    // Return empty array if not authenticated
    if (apiError.status === 401) {
      return []
    }
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch all achievements with the user's earned status
 * NOTE: Backend only returns unlocked achievements. This hook maintains
 * backward compatibility by returning only earned achievements.
 * To fetch ALL achievements (earned + unearned), use a separate endpoint.
 */
export function useAchievements() {
  return useQuery({
    queryKey: ['user-achievements'],
    queryFn: fetchUserAchievements,
    retry: false, // Don't retry on auth failures
  })
}

/**
 * Fetch only the achievements the user has earned
 */
async function fetchEarnedAchievements(): Promise<UserAchievement[]> {
  try {
    const response = await apiClient.get<UserAchievementResponse[]>('/user/achievements')

    return response.data.map((achievement) => ({
      id: achievement.id,
      name: achievement.name,
      description: achievement.description ?? '', // Default empty string for compatibility
      badge_id: achievement.badge_id,
      icon: achievement.badge_id ?? '', // Default empty string for compatibility
      rarity: achievement.rarity,
      points: 0, // Default points value for compatibility
      unlocked_at: achievement.unlocked_at,
      created_at: new Date().toISOString(), // Default for compatibility
    }))
  } catch (error) {
    const apiError = handleApiError(error)
    // Return empty array if not authenticated
    if (apiError.status === 401) {
      return []
    }
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch only achievements the user has earned
 */
export function useEarnedAchievements() {
  return useQuery({
    queryKey: ['user-achievements', 'earned'],
    queryFn: fetchEarnedAchievements,
    retry: false, // Don't retry on auth failures
  })
}

/**
 * Fetch achievements for a specific user (for public profiles)
 * NOTE: Backend endpoint for public user achievements not yet implemented.
 * This hook returns empty array for now. Will be implemented when
 * GET /api/v1/users/{user_id}/achievements endpoint is available.
 */
async function fetchUserPublicAchievements(userId: string): Promise<UserAchievement[]> {
  // TODO: Implement when backend adds public profile achievements endpoint
  // For now, return empty array to maintain compatibility
  console.warn(`Public achievements endpoint not yet implemented for user ${userId}`)
  return []
}

/**
 * Hook to fetch achievements for a specific user's public profile
 */
export function useUserPublicAchievements(userId: string) {
  return useQuery({
    queryKey: ['achievements', 'user', userId],
    queryFn: () => fetchUserPublicAchievements(userId),
    enabled: !!userId,
  })
}

/**
 * Fetch achievement count for the current user
 */
async function fetchAchievementCount(): Promise<{ earned: number; total: number }> {
  try {
    const response = await apiClient.get<UserAchievementResponse[]>('/user/achievements')

    return {
      earned: response.data.length,
      total: response.data.length, // Backend doesn't return total achievements yet
    }
  } catch (error) {
    const apiError = handleApiError(error)
    // Return zero counts if not authenticated
    if (apiError.status === 401) {
      return { earned: 0, total: 0 }
    }
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch achievement count
 */
export function useAchievementCount() {
  return useQuery({
    queryKey: ['user-achievements', 'count'],
    queryFn: fetchAchievementCount,
    retry: false, // Don't retry on auth failures
  })
}
