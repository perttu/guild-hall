/**
 * Example Usage of API Client
 *
 * This file demonstrates how to use the centralized API client
 * for common backend operations.
 */

import apiClient, { handleApiError, setTokens, clearTokens } from './api-client'

/**
 * Authentication Examples
 */

// Login
export async function login(email: string, password: string) {
  try {
    const response = await apiClient.post('/auth/login', {
      email,
      password,
    })

    const { access_token, refresh_token, user } = response.data

    // Store tokens for future requests
    setTokens(access_token, refresh_token)

    return { user, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Register
export async function register(email: string, password: string, display_name?: string) {
  try {
    const response = await apiClient.post('/auth/register', {
      email,
      password,
      display_name,
    })

    const { access_token, refresh_token, user } = response.data

    // Store tokens
    setTokens(access_token, refresh_token)

    return { user, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Logout
export function logout() {
  clearTokens()
  // Optionally redirect to login page
  // window.location.href = '/login'
}

/**
 * Quest Examples
 */

// Get all quests (public endpoint - no auth required)
export async function getQuests(filters?: {
  category_id?: string
  difficulty?: 'easy' | 'medium' | 'hard'
  search?: string
  limit?: number
  offset?: number
}) {
  try {
    const response = await apiClient.get('/quests', { params: filters })
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Get quest details (public for published, auth for draft)
export async function getQuestDetail(questId: string) {
  try {
    const response = await apiClient.get(`/quests/${questId}`)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Accept a quest (requires authentication)
export async function acceptQuest(questId: string) {
  try {
    const response = await apiClient.post(`/quests/${questId}/accept`)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Complete a quest (requires authentication)
export async function completeQuest(questId: string) {
  try {
    const response = await apiClient.post(`/quests/${questId}/complete`)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

/**
 * User Profile Examples
 */

// Get user profile (requires authentication)
export async function getUserProfile() {
  try {
    const response = await apiClient.get('/user/profile')
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Update user profile (requires authentication)
export async function updateUserProfile(updates: {
  display_name?: string
  avatar_url?: string
  bio?: string
}) {
  try {
    const response = await apiClient.put('/user/profile', updates)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

/**
 * Objective Evidence Examples
 */

// Submit evidence for an objective (requires authentication)
export async function submitEvidence(objectiveId: string, evidence: string) {
  try {
    const response = await apiClient.post(`/user/objectives/${objectiveId}/submit`, {
      evidence,
    })
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

/**
 * GM Examples (requires GM role)
 */

// Get evidence review queue (GM only)
export async function getEvidenceQueue(filters?: {
  quest_id?: string
  user_id?: string
  limit?: number
  offset?: number
}) {
  try {
    const response = await apiClient.get('/gm/evidence/queue', { params: filters })
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Approve evidence (GM only)
export async function approveEvidence(userId: string, objectiveId: string) {
  try {
    const response = await apiClient.post(`/gm/evidence/${userId}/${objectiveId}/approve`)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Reject evidence (GM only)
export async function rejectEvidence(userId: string, objectiveId: string, feedback: string) {
  try {
    const response = await apiClient.post(`/gm/evidence/${userId}/${objectiveId}/reject`, {
      feedback,
    })
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

/**
 * Admin Examples (requires admin role)
 */

// Create category (admin only)
export async function createCategory(data: {
  name: string
  icon?: string
  description?: string
}) {
  try {
    const response = await apiClient.post('/admin/categories', data)
    return { data: response.data, success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

// Delete category (admin only)
export async function deleteCategory(categoryId: string) {
  try {
    await apiClient.delete(`/admin/categories/${categoryId}`)
    return { success: true }
  } catch (error) {
    const { message, status } = handleApiError(error)
    return { error: message, status, success: false }
  }
}

/**
 * Usage in React Components
 */

/*
// Login form
async function handleLogin(email: string, password: string) {
  const result = await login(email, password)

  if (result.success) {
    console.log('Logged in as:', result.user)
    router.push('/dashboard')
  } else {
    setError(result.error)
  }
}

// Accept quest button
async function handleAcceptQuest(questId: string) {
  const result = await acceptQuest(questId)

  if (result.success) {
    toast.success('Quest accepted!')
    router.push('/my-quests')
  } else {
    if (result.status === 401) {
      router.push('/login')
    } else {
      toast.error(result.error)
    }
  }
}

// Submit evidence form
async function handleSubmitEvidence(objectiveId: string, evidence: string) {
  const result = await submitEvidence(objectiveId, evidence)

  if (result.success) {
    toast.success('Evidence submitted for review!')
    refetch()
  } else {
    toast.error(result.error)
  }
}
*/
