'use client'

import { useMutation, useQueryClient } from '@tanstack/react-query'
import apiClient from '@/services/api-client'
import type { UserQuestResponse } from '@/lib/types/api-quest'

export interface AcceptQuestOptions {
  onSuccess?: (userQuest: UserQuestResponse) => void
  onError?: (error: Error) => void
}

export interface AcceptQuestParams {
  questId: string
  exclusiveCode?: string
}

/**
 * Accept a quest by calling POST /api/v1/quests/{id}/accept
 * For exclusive quests, sends the exclusive_code to the backend for validation.
 * @param params - Either a questId string or an AcceptQuestParams object
 */
async function acceptQuest(params: string | AcceptQuestParams): Promise<UserQuestResponse> {
  const questId = typeof params === 'string' ? params : params.questId
  const exclusiveCode = typeof params === 'string' ? undefined : params.exclusiveCode

  // Always send request body with exclusive_code for backend validation
  // Backend will validate the code if the quest is exclusive
  const { data } = await apiClient.post<UserQuestResponse>(
    `/quests/${questId}/accept`,
    { exclusive_code: exclusiveCode }
  )

  // Backend now returns the real user_quests.id for compatibility with Supabase flows
  return data
}

/**
 * React Query mutation hook for accepting quests
 */
export function useAcceptQuest(options?: AcceptQuestOptions) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: acceptQuest,
    onSuccess: async (data) => {
      // Invalidate and refetch user quests before redirecting
      // This prevents the "Quest not found" flash on the destination page
      await queryClient.invalidateQueries({ queryKey: ['userQuests'] })
      await queryClient.refetchQueries({ queryKey: ['userQuests'] })
      queryClient.invalidateQueries({ queryKey: ['quest', data.quest_id] })
      queryClient.invalidateQueries({ queryKey: ['quests'] })

      options?.onSuccess?.(data)
    },
    onError: (error: Error) => {
      options?.onError?.(error)
    },
  })
}
