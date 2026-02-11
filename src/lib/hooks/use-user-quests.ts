'use client'

import { useQuery } from '@tanstack/react-query'
import apiClient from '@/services/api-client'
import type { MyQuestResponse } from '@/lib/types/api-quest'

export type UserQuestStatus = 'accepted' | 'in_progress' | 'completed' | 'abandoned' | 'ready_to_claim' | 'awaiting_final_approval' | 'expired'

export interface UseUserQuestsOptions {
  status?: UserQuestStatus | UserQuestStatus[]
  enabled?: boolean
}

/**
 * Fetch user's quests from backend API
 */
async function fetchUserQuests(
  status?: UserQuestStatus | UserQuestStatus[]
): Promise<MyQuestResponse[]> {
  const params: Record<string, string> = {}

  if (status) {
    // Backend API accepts single status value, not array
    // If array provided, use the first one (or modify backend to support array)
    params.status = Array.isArray(status) ? status[0] : status
  }

  const { data } = await apiClient.get<MyQuestResponse[]>('/user/quests', { params })

  // Add compatibility aliases (backend now returns real user_quests.id)
  return data.map(quest => ({
    ...quest,
    objectivesCount: quest.objectives_total,
    completedObjectivesCount: quest.objectives_completed,
  }))
}

/**
 * React Query hook to fetch user's quests
 */
export function useUserQuests(options: UseUserQuestsOptions = {}) {
  const { status, enabled = true } = options

  return useQuery({
    queryKey: ['userQuests', status],
    queryFn: () => fetchUserQuests(status),
    enabled,
  })
}

/**
 * Calculate progress percentage for a user quest
 * Note: Backend now provides completion_percentage directly
 */
export function calculateQuestProgress(
  completedObjectives: number,
  totalObjectives: number
): number {
  if (totalObjectives === 0) return 0
  return Math.round((completedObjectives / totalObjectives) * 100)
}

/**
 * Get status display info
 */
export function getUserQuestStatusInfo(status: UserQuestStatus): {
  label: string
  color: string
  variant: 'default' | 'secondary' | 'destructive' | 'outline'
} {
  const statusMap: Record<string, { label: string; color: string; variant: 'default' | 'secondary' | 'destructive' | 'outline' }> = {
    accepted: { label: 'Accepted', color: 'bg-blue-500', variant: 'secondary' },
    in_progress: { label: 'In Progress', color: 'bg-amber-500', variant: 'default' },
    ready_to_claim: { label: 'Ready to Claim', color: 'bg-green-500', variant: 'default' },
    awaiting_final_approval: { label: 'Awaiting Approval', color: 'bg-purple-500', variant: 'default' },
    completed: { label: 'Completed', color: 'bg-green-500', variant: 'default' },
    abandoned: { label: 'Abandoned', color: 'bg-gray-500', variant: 'outline' },
    expired: { label: 'Expired', color: 'bg-red-500', variant: 'destructive' },
  }

  return statusMap[status] || { label: status, color: 'bg-gray-500', variant: 'outline' }
}

// Type alias for compatibility with existing code
export type UserQuestWithQuest = MyQuestResponse
