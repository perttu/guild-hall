'use client'

import { useQuery } from '@tanstack/react-query'
import apiClient, { handleApiError } from '@/services/api-client'

/**
 * Tier info for leaderboard display
 */
export interface LeaderboardTierInfo {
  name: string
  icon: string
  color: string
}

/**
 * Leaderboard entry type matching backend API response
 */
export interface LeaderboardEntry {
  id: string // Compatibility alias for user_id
  rank: number
  user_id: string
  display_name: string | null
  avatar_url: string | null
  points: number
  quests_completed: number
  achievements_count: number
  tier?: LeaderboardTierInfo
}

/**
 * Backend API response format for leaderboard
 */
interface LeaderboardResponse {
  entries: Array<{
    rank: number
    user_id: string
    display_name: string | null
    avatar_url: string | null
    points: number
    quests_completed: number
    achievements_count: number
  }>
  current_user_rank: number | null
}

/**
 * Get tier info based on points (client-side calculation)
 */
function getTierFromPoints(points: number): LeaderboardTierInfo {
  // Tier thresholds (can be fetched from backend in future)
  if (points >= 10000) {
    return { name: 'Master', icon: 'Crown', color: 'purple' }
  } else if (points >= 5000) {
    return { name: 'Expert', icon: 'Star', color: 'blue' }
  } else if (points >= 2000) {
    return { name: 'Journeyman', icon: 'Award', color: 'yellow' }
  } else {
    return { name: 'Apprentice', icon: 'Sprout', color: 'green' }
  }
}

/**
 * Fetch leaderboard data from backend API
 */
async function fetchLeaderboard(period: 'all_time' | 'month' | 'week' = 'all_time'): Promise<{
  entries: LeaderboardEntry[]
  currentUserRank: number | null
}> {
  try {
    const response = await apiClient.get<LeaderboardResponse>('/leaderboard', {
      params: { period },
    })

    // Transform backend entries to include tier information
    const entries = response.data.entries.map((entry) => ({
      ...entry,
      id: entry.user_id, // Add id alias for backward compatibility
      tier: getTierFromPoints(entry.points),
    }))

    return {
      entries,
      currentUserRank: response.data.current_user_rank,
    }
  } catch (error) {
    const apiError = handleApiError(error)
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch leaderboard data
 * @param period - Time period for leaderboard (all_time|month|week)
 */
export function useLeaderboard(period: 'all_time' | 'month' | 'week' = 'all_time') {
  return useQuery({
    queryKey: ['leaderboard', period],
    queryFn: () => fetchLeaderboard(period),
    staleTime: 30 * 1000, // 30 seconds - leaderboard can be slightly stale
    select: (data) => data.entries, // Return just the entries array for backward compatibility
  })
}

/**
 * Fetch the current user's rank from backend
 */
async function fetchUserRank(): Promise<{ rank: number; total: number } | null> {
  try {
    const response = await apiClient.get<LeaderboardResponse>('/leaderboard')

    if (response.data.current_user_rank === null) {
      return null
    }

    return {
      rank: response.data.current_user_rank,
      total: response.data.entries.length, // Backend doesn't return total yet, using entries length
    }
  } catch (error) {
    const apiError = handleApiError(error)
    // Return null if not authenticated or not on leaderboard
    if (apiError.status === 401) {
      return null
    }
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch the current user's rank on the leaderboard
 */
export function useUserRank() {
  return useQuery({
    queryKey: ['leaderboard', 'user-rank'],
    queryFn: fetchUserRank,
    staleTime: 30 * 1000,
    retry: false, // Don't retry on auth failures
  })
}

/**
 * Fetch top N users for a compact leaderboard display
 */
async function fetchTopUsers(count: number = 5): Promise<LeaderboardEntry[]> {
  try {
    const response = await apiClient.get<LeaderboardResponse>('/leaderboard', {
      params: { period: 'all_time' },
    })

    // Take only the top N entries
    const topEntries = response.data.entries.slice(0, count)

    return topEntries.map((entry) => ({
      ...entry,
      id: entry.user_id, // Add id alias for backward compatibility
      tier: getTierFromPoints(entry.points),
    }))
  } catch (error) {
    const apiError = handleApiError(error)
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch top N users for compact display
 */
export function useTopUsers(count: number = 5) {
  return useQuery({
    queryKey: ['leaderboard', 'top', count],
    queryFn: () => fetchTopUsers(count),
    staleTime: 60 * 1000, // 1 minute
  })
}
