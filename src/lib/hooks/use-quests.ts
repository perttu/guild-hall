'use client'

import { useQuery } from '@tanstack/react-query'
import apiClient from '@/services/api-client'
import type { QuestListResponse, QuestFilters } from '@/lib/types/api-quest'
import { mapDifficultyToApi, mapDifficultyFromApi } from '@/lib/types/api-quest'
import type { Quest } from '@/lib/types/quest'

/**
 * Fetch quests from backend API
 */
async function fetchQuests(filters?: QuestFilters): Promise<Quest[]> {
  const params: Record<string, string | number> = {}

  if (filters?.category_id) {
    params.category_id = filters.category_id
  }
  if (filters?.difficulty) {
    // Convert UI difficulty (Apprentice/Journeyman/Expert/Master) to API difficulty (easy/medium/hard)
    const apiDifficulty = mapDifficultyToApi(filters.difficulty)
    if (apiDifficulty) {
      params.difficulty = apiDifficulty
    }
  }
  if (filters?.search) {
    params.search = filters.search
  }
  if (filters?.limit !== undefined) {
    params.limit = filters.limit
  }
  if (filters?.offset !== undefined) {
    params.offset = filters.offset
  }

  const { data } = await apiClient.get<QuestListResponse>('/quests', { params })

  // Transform API response to Quest type for compatibility
  return data.items.map(quest => ({
    ...quest,
    status: 'published' as const, // Backend only returns published quests
    category_id: quest.category?.id ?? null,
    xp_reward: quest.points, // Required number field for Quest type
    time_limit_days: quest.completion_days,
    difficulty: mapDifficultyFromApi(quest.difficulty), // Convert 'easy'|'medium'|'hard' to 'Apprentice'|'Journeyman'|'Expert'
    resources: quest.resources ?? [], // Empty array for compatibility (backend doesn't return resources in list view)
    is_template: quest.is_template ?? false,
    is_exclusive: quest.is_exclusive ?? false,
    is_side_quest: quest.is_side_quest ?? false,
    created_by: quest.created_by ?? '',
    created_at: quest.created_at ?? new Date().toISOString(),
    updated_at: quest.updated_at ?? new Date().toISOString(),
    featured: quest.featured ?? false,
    completion_days: quest.completion_days,
  } as Quest))
}

/**
 * React Query hook to fetch quests with optional filters
 */
export function useQuests(filters?: QuestFilters) {
  return useQuery({
    queryKey: ['quests', filters],
    queryFn: () => fetchQuests(filters),
  })
}

/**
 * Hook to get available quests (published quests)
 * Note: Backend only returns published quests by default
 */
export function useAvailableQuests(userId?: string, filters?: QuestFilters) {
  const questsQuery = useQuests(filters)

  // Backend API only returns published quests, so no filtering needed
  return questsQuery
}
