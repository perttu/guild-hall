import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { useObjectives } from '@/lib/hooks/use-objectives'
import { createWrapper } from '@/tests/utils/test-utils'
import type { ObjectiveProgress } from '@/lib/hooks/use-objectives'

// Mock API client - must be defined outside vi.mock to avoid hoisting issues
vi.mock('@/services/api-client', () => ({
  apiClient: {
    get: vi.fn(),
  },
  handleApiError: vi.fn((error) => ({
    message: error.message || 'API error',
    status: 500,
  })),
}))

// Import mocked functions
import { apiClient } from '@/services/api-client'
const mockGet = vi.mocked(apiClient.get)

// Mock objective data matching backend API response
const mockObjectives: ObjectiveProgress[] = [
  {
    id: 'obj-1',
    title: 'Find the dragon lair',
    description: "Locate the entrance to the dragon's lair",
    evidence_required: true,
    evidence_type: 'text',
    depends_on_id: null,
    order: 0,
    status: 'available',
    evidence: null,
    submitted_at: null,
    reviewed_at: null,
    feedback: null,
    is_unlocked: true, // Backend calculates this
  },
  {
    id: 'obj-2',
    title: 'Defeat the dragon',
    description: 'Slay the dragon in combat',
    evidence_required: true,
    evidence_type: 'link',
    depends_on_id: 'obj-1',
    order: 1,
    status: 'locked',
    evidence: null,
    submitted_at: null,
    reviewed_at: null,
    feedback: null,
    is_unlocked: false, // Backend calculates this (dependency not met)
  },
]

describe('useObjectives', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should fetch objectives with progress from backend API', async () => {
    mockGet.mockResolvedValue({ data: mockObjectives })

    const { result } = renderHook(() => useObjectives('quest-1'), {
      wrapper: createWrapper(),
    })

    expect(result.current.isLoading).toBe(true)

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(mockGet).toHaveBeenCalledWith('/user/quests/quest-1/objectives')
    expect(result.current.data).toHaveLength(2)
    expect(result.current.data?.[0].title).toBe('Find the dragon lair')
    expect(result.current.data?.[0].is_unlocked).toBe(true)
    expect(result.current.data?.[1].title).toBe('Defeat the dragon')
    expect(result.current.data?.[1].is_unlocked).toBe(false)
  })

  it('should include user progress fields', async () => {
    const objectivesWithProgress: ObjectiveProgress[] = [
      {
        ...mockObjectives[0],
        status: 'submitted',
        evidence: 'I found the lair at coordinates X,Y',
        submitted_at: '2024-01-01T10:00:00Z',
        reviewed_at: null,
        feedback: null,
      },
    ]

    mockGet.mockResolvedValue({ data: objectivesWithProgress })

    const { result } = renderHook(() => useObjectives('quest-1'), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data?.[0].status).toBe('submitted')
    expect(result.current.data?.[0].evidence).toBe('I found the lair at coordinates X,Y')
    expect(result.current.data?.[0].submitted_at).toBe('2024-01-01T10:00:00Z')
  })

  it('should return empty array when no objectives', async () => {
    mockGet.mockResolvedValue({ data: [] })

    const { result } = renderHook(() => useObjectives('quest-1'), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data).toEqual([])
  })

  it('should handle API errors gracefully', async () => {
    mockGet.mockRejectedValue(new Error('Quest not accepted'))

    const { result } = renderHook(() => useObjectives('quest-1'), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })

    expect(result.current.error?.message).toContain('Quest not accepted')
  })

  it('should not fetch when questId is empty', () => {
    mockGet.mockResolvedValue({ data: mockObjectives })

    const { result } = renderHook(() => useObjectives(''), {
      wrapper: createWrapper(),
    })

    // Query should be disabled
    expect(result.current.isLoading).toBe(false)
    expect(mockGet).not.toHaveBeenCalled()
  })
})
