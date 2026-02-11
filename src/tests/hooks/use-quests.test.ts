import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, waitFor } from '@testing-library/react'
import { useQuests } from '@/lib/hooks/use-quests'
import { createWrapper } from '@/tests/utils/test-utils'
import { createApiMock, mockLocalStorage, setMockTokens } from '@/tests/mocks/api-client-mock'
import MockAdapter from 'axios-mock-adapter'

// Mock API response data (backend format)
const mockApiQuests = {
  items: [
    {
      id: 'quest-1',
      title: 'Defeat the Dragon',
      description: 'A fearsome dragon terrorizes the village',
      points: 500,
      difficulty: 'hard',
      status: 'published',
      category: {
        id: 'cat-combat',
        name: 'Combat',
      },
      completion_days: 7,
      featured: false,
      is_template: false,
      is_exclusive: false,
      is_side_quest: false,
      created_by: 'gm-1',
      created_at: '2024-01-01T00:00:00.000Z',
      updated_at: '2024-01-01T00:00:00.000Z',
    },
    {
      id: 'quest-2',
      title: 'Gather Herbs',
      description: 'Collect 10 moonflowers',
      points: 150,
      difficulty: 'easy',
      status: 'published',
      category: {
        id: 'cat-gathering',
        name: 'Gathering',
      },
      completion_days: 3,
      featured: false,
      is_template: false,
      is_exclusive: false,
      is_side_quest: false,
      created_by: 'gm-1',
      created_at: '2024-01-02T00:00:00.000Z',
      updated_at: '2024-01-02T00:00:00.000Z',
    },
  ],
  total: 2,
  limit: 100,
  offset: 0,
}

describe('useQuests', () => {
  let apiMock: MockAdapter

  beforeEach(() => {
    mockLocalStorage()
    setMockTokens()
    apiMock = createApiMock()
  })

  afterEach(() => {
    apiMock.reset()
    vi.clearAllMocks()
  })

  it('should fetch quests successfully', async () => {
    apiMock.onGet('/quests').reply(200, mockApiQuests)

    const { result } = renderHook(() => useQuests(), {
      wrapper: createWrapper(),
    })

    expect(result.current.isLoading).toBe(true)

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data).toHaveLength(2)
    expect(result.current.data?.[0].title).toBe('Defeat the Dragon')
    expect(result.current.data?.[1].title).toBe('Gather Herbs')
    expect(result.current.error).toBeNull()
  })

  it('should filter quests by category', async () => {
    const filteredResponse = {
      ...mockApiQuests,
      items: [mockApiQuests.items[0]],
      total: 1,
    }

    apiMock.onGet('/quests').reply(200, filteredResponse)

    const { result } = renderHook(
      () => useQuests({ category_id: 'cat-combat' }),
      { wrapper: createWrapper() }
    )

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data).toHaveLength(1)
    expect(result.current.data?.[0].title).toBe('Defeat the Dragon')
  })

  it('should handle error state', async () => {
    apiMock.onGet('/quests').reply(500, { detail: 'Internal server error' })

    const { result } = renderHook(() => useQuests(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.error).toBeTruthy()
  })

  it('should return empty array when no quests found', async () => {
    const emptyResponse = {
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    }

    apiMock.onGet('/quests').reply(200, emptyResponse)

    const { result } = renderHook(() => useQuests(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.data).toEqual([])
  })

  it('should call API with correct endpoint', async () => {
    apiMock.onGet('/quests').reply(200, mockApiQuests)

    const { result } = renderHook(() => useQuests(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    // Verify API was called
    expect(apiMock.history.get.length).toBe(1)
    expect(apiMock.history.get[0].url).toBe('/quests')
  })

  it('should return quests with published status', async () => {
    apiMock.onGet('/quests').reply(200, mockApiQuests)

    const { result } = renderHook(() => useQuests(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    // All quests from backend should have 'published' status
    expect(result.current.data?.[0].status).toBe('published')
  })
})
