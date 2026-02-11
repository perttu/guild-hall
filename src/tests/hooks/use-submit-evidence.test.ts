import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { useSubmitEvidence } from '@/lib/hooks/use-submit-evidence'
import { createWrapper } from '@/tests/utils/test-utils'
import type { UserObjectiveResponse } from '@/lib/hooks/use-submit-evidence'

// Mock API client - must be defined outside vi.mock to avoid hoisting issues
vi.mock('@/services/api-client', () => ({
  apiClient: {
    post: vi.fn(),
  },
  handleApiError: vi.fn((error) => ({
    message: error.message || 'API error',
    status: 500,
  })),
}))

// Import mocked functions
import { apiClient } from '@/services/api-client'
const mockPost = vi.mocked(apiClient.post)

// Mock successful response from backend
const mockUserObjectiveResponse: UserObjectiveResponse = {
  user_id: 'user-123',
  objective_id: 'objective-uuid-456',
  status: 'submitted',
  evidence: 'My evidence text',
  submitted_at: '2024-01-01T10:00:00Z',
  reviewed_at: null,
  feedback: null,
  reviewer_id: null,
}

describe('useSubmitEvidence', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should submit text evidence successfully (legacy format)', async () => {
    mockPost.mockResolvedValue({ data: mockUserObjectiveResponse })

    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        userObjectiveId: 'objective-uuid-456',
        evidenceText: 'My evidence text',
      })
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(mockPost).toHaveBeenCalledWith('/user/objectives/objective-uuid-456/submit', {
      evidence: 'My evidence text',
    })
    expect(result.current.data?.status).toBe('submitted')
  })

  it('should submit URL evidence successfully (legacy format)', async () => {
    const responseWithUrl = {
      ...mockUserObjectiveResponse,
      evidence: 'https://example.com/proof',
    }
    mockPost.mockResolvedValue({ data: responseWithUrl })

    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        userObjectiveId: 'objective-uuid-456',
        evidenceUrl: 'https://example.com/proof',
      })
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(mockPost).toHaveBeenCalledWith('/user/objectives/objective-uuid-456/submit', {
      evidence: 'https://example.com/proof',
    })
  })

  it('should submit evidence with new format (objectiveId + evidence)', async () => {
    mockPost.mockResolvedValue({ data: mockUserObjectiveResponse })

    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        objectiveId: 'objective-uuid-456',
        evidence: 'Direct evidence string',
      })
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(mockPost).toHaveBeenCalledWith('/user/objectives/objective-uuid-456/submit', {
      evidence: 'Direct evidence string',
    })
  })

  it('should handle validation error for missing evidence', async () => {
    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        userObjectiveId: 'objective-uuid-456',
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('Evidence cannot be empty')
    expect(mockPost).not.toHaveBeenCalled()
  })

  it('should handle validation error for empty evidence string', async () => {
    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        objectiveId: 'objective-uuid-456',
        evidence: '   ', // Whitespace only
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('Evidence cannot be empty')
  })

  it('should handle missing objective ID', async () => {
    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        evidence: 'Some evidence',
        // Missing both objectiveId and userObjectiveId
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('Objective ID is required')
  })

  it('should handle backend error (objective locked)', async () => {
    mockPost.mockRejectedValue({
      response: {
        status: 400,
        data: { detail: 'Objective is locked (dependencies not met)' },
      },
      message: 'Objective is locked (dependencies not met)',
    })

    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        objectiveId: 'objective-uuid-locked',
        evidence: 'Trying to submit locked objective',
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('locked')
  })

  it('should handle backend error (quest not accepted)', async () => {
    mockPost.mockRejectedValue({
      response: {
        status: 404,
        data: { detail: 'Quest not found in user\'s accepted quests' },
      },
      message: 'Quest not found in user\'s accepted quests',
    })

    const { result } = renderHook(() => useSubmitEvidence(), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        objectiveId: 'objective-uuid-456',
        evidence: 'Evidence for unaccepted quest',
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('Quest not found')
  })

  it('should call onSuccess callback when evidence is submitted', async () => {
    mockPost.mockResolvedValue({ data: mockUserObjectiveResponse })

    const onSuccess = vi.fn()

    const { result } = renderHook(() => useSubmitEvidence({ onSuccess }), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        userObjectiveId: 'objective-uuid-456',
        evidenceText: 'Evidence',
      })
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(onSuccess).toHaveBeenCalled()
  })

  it('should call onError callback when submission fails', async () => {
    mockPost.mockRejectedValue(new Error('Network error'))

    const onError = vi.fn()

    const { result } = renderHook(() => useSubmitEvidence({ onError }), {
      wrapper: createWrapper(),
    })

    await act(async () => {
      result.current.mutate({
        objectiveId: 'objective-uuid-456',
        evidence: 'Evidence',
      })
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(onError).toHaveBeenCalled()
    expect(onError).toHaveBeenCalledWith(expect.objectContaining({
      message: expect.stringContaining('Network error'),
    }))
  })
})
