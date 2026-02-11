'use client'

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { apiClient, handleApiError } from '@/services/api-client'

/**
 * Request body for submitting evidence
 */
export interface SubmitEvidenceRequest {
  evidence: string
}

/**
 * Response from backend after submitting evidence
 */
export interface UserObjectiveResponse {
  user_id: string
  objective_id: string
  status: 'locked' | 'available' | 'submitted' | 'approved' | 'rejected'
  evidence: string | null
  submitted_at: string | null
  reviewed_at: string | null
  feedback: string | null
  reviewer_id: string | null
}

/**
 * Options for useSubmitEvidence hook
 */
export interface SubmitEvidenceOptions {
  onSuccess?: () => void
  onError?: (error: Error) => void
}

/**
 * Submit evidence data (supports both old and new interfaces)
 * Backend API only accepts a single 'evidence' string
 */
export interface SubmitEvidenceData {
  objectiveId?: string // New API format
  userObjectiveId?: string // Legacy format (maps to objectiveId)
  evidence?: string // Direct evidence string
  evidenceText?: string // Legacy text evidence
  evidenceUrl?: string // Legacy URL evidence
}

/**
 * Submit evidence for an objective
 * Calls POST /api/v1/user/objectives/{objective_id}/submit
 */
async function submitEvidence(
  data: SubmitEvidenceData
): Promise<UserObjectiveResponse> {
  // Extract objective ID (support both new and legacy formats)
  const objectiveId = data.objectiveId || data.userObjectiveId
  if (!objectiveId) {
    throw new Error('Objective ID is required')
  }

  // Extract evidence (support both new and legacy formats)
  const evidence = data.evidence || data.evidenceText || data.evidenceUrl || ''

  // Validate evidence is not empty
  if (!evidence || evidence.trim().length === 0) {
    throw new Error('Evidence cannot be empty')
  }

  try {
    const response = await apiClient.post<UserObjectiveResponse>(
      `/user/objectives/${objectiveId}/submit`,
      { evidence } as SubmitEvidenceRequest
    )
    return response.data
  } catch (error) {
    const apiError = handleApiError(error)
    throw new Error(apiError.message)
  }
}

/**
 * React Query mutation hook for submitting evidence
 *
 * Business Rules (enforced by backend):
 * - User must have accepted the parent quest
 * - Objective must be unlocked (no dependency or dependency approved)
 * - Evidence must not be empty
 *
 * Backend Actions:
 * - Creates/updates UserObjective with status='submitted'
 * - Stores evidence and submitted_at timestamp
 * - Sends notifications to GM users
 *
 * Returns:
 * - Updated UserObjective with status='submitted'
 *
 * Errors:
 * - 404: Objective not found or quest not accepted
 * - 400: Objective is locked (dependency not met)
 * - 422: Evidence validation failed
 */
export function useSubmitEvidence(options?: SubmitEvidenceOptions) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: submitEvidence,
    onSuccess: (data) => {
      // Invalidate objectives cache to refresh UI with new status
      queryClient.invalidateQueries({ queryKey: ['user-objectives'] })
      // Also invalidate user quests cache (affects progress percentages)
      queryClient.invalidateQueries({ queryKey: ['user-quests'] })

      options?.onSuccess?.()
    },
    onError: (error: Error) => {
      options?.onError?.(error)
    },
  })
}
