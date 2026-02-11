'use client'

import { useQuery } from '@tanstack/react-query'
import { apiClient, handleApiError } from '@/services/api-client'

/**
 * User-facing hooks for fetching quest objectives with progress.
 *
 * NOTE: This file was refactored in US-044 to call backend API instead of Supabase.
 * GM admin CRUD operations (create, update, delete, reorder) were removed.
 *
 * If you need GM admin hooks, see use-gm-objectives.ts (TODO: create if needed)
 */

/**
 * Objective Progress Response from backend
 * Combines Objective data with UserObjective progress
 */
export interface ObjectiveProgress {
  // Objective fields
  id: string
  title: string
  description: string | null
  evidence_required: boolean
  evidence_type: 'none' | 'text' | 'link' | 'text_or_link'
  depends_on_id: string | null
  order: number

  // UserObjective progress fields
  status: 'locked' | 'available' | 'submitted' | 'approved' | 'rejected'
  evidence: string | null
  submitted_at: string | null
  reviewed_at: string | null
  feedback: string | null
  is_unlocked: boolean
}

/**
 * Fetch quest objectives with user progress from backend API
 */
async function fetchObjectivesWithProgress(
  questId: string
): Promise<ObjectiveProgress[]> {
  try {
    const response = await apiClient.get<ObjectiveProgress[]>(
      `/user/quests/${questId}/objectives`
    )
    return response.data
  } catch (error) {
    const apiError = handleApiError(error)
    throw new Error(apiError.message)
  }
}

/**
 * Hook to fetch quest objectives with user progress
 * Calls GET /api/v1/user/quests/{quest_id}/objectives
 *
 * Returns objectives with:
 * - Objective details (title, description, evidence requirements)
 * - User progress (status, evidence, timestamps, feedback)
 * - is_unlocked boolean (calculated by backend based on dependencies)
 */
export function useObjectives(questId: string) {
  return useQuery({
    queryKey: ['user-objectives', questId],
    queryFn: () => fetchObjectivesWithProgress(questId),
    enabled: !!questId,
  })
}
