'use client'

import { useQuery } from '@tanstack/react-query'
import apiClient from '@/services/api-client'
import type { QuestDetailResponse, ObjectiveResponse } from '@/lib/types/api-quest'
import { mapDifficultyFromApi } from '@/lib/types/api-quest'
import type { QuestWithRelations, Objective } from '@/lib/types/quest'

/**
 * Transform API ObjectiveResponse to frontend Objective type
 */
function transformObjective(obj: ObjectiveResponse, questId: string): Objective {
  return {
    id: obj.id,
    quest_id: questId,
    title: obj.title,
    description: obj.description,
    points: 0, // Backend doesn't track points per objective
    display_order: obj.order,
    depends_on_id: obj.depends_on_id,
    evidence_required: obj.evidence_required,
    evidence_type: obj.evidence_type,
    resource_url: null, // Not provided by backend in this format
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  }
}

/**
 * Fetch a single quest by ID from backend API
 */
async function fetchQuest(questId: string): Promise<QuestWithRelations | null> {
  try {
    const { data } = await apiClient.get<QuestDetailResponse>(`/quests/${questId}`)

    // Transform to QuestWithRelations type for compatibility
    return {
      ...data,
      category_id: data.category?.id ?? null,
      category: data.category ?? null,
      xp_reward: data.points,
      time_limit_days: data.completion_days,
      difficulty: mapDifficultyFromApi(data.difficulty),
      resources: data.resources ?? [],
      is_template: data.is_template ?? false,
      is_exclusive: data.is_exclusive ?? false,
      is_side_quest: data.is_side_quest ?? false,
      created_by: data.created_by ?? '',
      created_at: data.created_at ?? new Date().toISOString(),
      updated_at: data.updated_at ?? new Date().toISOString(),
      featured: data.featured ?? false,
      completion_days: data.completion_days,
      objectives: (data.objectives ?? []).map(obj => transformObjective(obj, data.id)),
    } as QuestWithRelations
  } catch (error) {
    // Return null for 404 errors (quest not found)
    if ((error as any)?.response?.status === 404) {
      return null
    }
    throw error
  }
}

/**
 * React Query hook to fetch a single quest by ID
 */
export function useQuest(questId: string | undefined) {
  return useQuery({
    queryKey: ['quest', questId],
    queryFn: () => fetchQuest(questId!),
    enabled: !!questId,
  })
}
