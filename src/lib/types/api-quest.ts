/**
 * API Quest Types
 *
 * Type definitions for quest-related API responses from the backend.
 * These match the schemas defined in the OpenAPI spec (docs/api/openapi.json)
 */

/**
 * Category response from API
 */
export interface CategoryResponse {
  id: string // UUID
  name: string
  icon: string | null
}

/**
 * Objective response for quest details
 */
export interface ObjectiveResponse {
  id: string // UUID
  title: string
  description: string | null
  evidence_required: boolean
  evidence_type: 'none' | 'text' | 'link' | 'text_or_link'
  depends_on_id: string | null // UUID
  order: number
}

/**
 * Quest response for listings (GET /api/v1/quests)
 */
export interface QuestResponse {
  id: string // UUID
  title: string
  description: string | null
  points: number
  difficulty: 'easy' | 'medium' | 'hard'
  status: 'draft' | 'published' | 'archived' // Added for compatibility
  category?: CategoryResponse | null
  category_id: string | null // Added for compatibility
  objectives_count: number
  acceptance_deadline: string | null // ISO 8601 datetime
  completion_days: number | null
  xp_reward?: number // Alias for points (compatibility)
  time_limit_days: number | null // Alias for completion_days (compatibility)
  deadline: string | null // For compatibility
  is_template?: boolean
  template_id: string | null
  narrative_context: string | null
  transformation_goal: string | null
  reward_description: string | null
  resources?: unknown[]
  design_notes: string | null
  featured?: boolean
  badge_url: string | null
  featured_image_url: string | null
  is_exclusive?: boolean
  exclusive_code: string | null
  is_side_quest?: boolean
  created_by?: string
  created_at?: string
  updated_at?: string
  published_at: string | null
  archived_at: string | null
  short_description: string | null
}

/**
 * Quest detail response (GET /api/v1/quests/{id})
 */
export interface QuestDetailResponse {
  id: string // UUID
  title: string
  description: string | null
  points: number
  difficulty: 'easy' | 'medium' | 'hard'
  status: 'draft' | 'published' | 'archived'
  category?: CategoryResponse | null
  category_id: string | null // Added for compatibility
  objectives: ObjectiveResponse[]
  acceptance_deadline: string | null // ISO 8601 datetime
  completion_days: number | null
  xp_reward?: number // Alias for points (compatibility)
  time_limit_days: number | null // Alias for completion_days (compatibility)
  deadline: string | null // For compatibility
  is_template?: boolean
  template_id: string | null
  narrative_context: string | null
  transformation_goal: string | null
  reward_description: string | null
  resources?: unknown[]
  design_notes: string | null
  featured?: boolean
  badge_url: string | null
  featured_image_url: string | null
  is_exclusive?: boolean
  exclusive_code: string | null
  is_side_quest?: boolean
  created_by?: string
  created_at?: string
  updated_at?: string
  published_at: string | null
  archived_at: string | null
  short_description: string | null
  requires_final_approval?: boolean
}

/**
 * Paginated quest list response
 */
export interface QuestListResponse {
  items: QuestResponse[]
  total: number
  limit: number
  offset: number
}

/**
 * UserQuest response (POST /api/v1/quests/{id}/accept)
 */
export interface UserQuestResponse {
  id: string // UserQuest ID (database primary key)
  user_id: string // UUID
  quest_id: string // UUID
  status: 'accepted' | 'in_progress' | 'completed' | 'abandoned' | 'ready_to_claim' | 'awaiting_final_approval' | 'expired'
  accepted_at: string // ISO 8601 datetime
  deadline: string // ISO 8601 datetime
  extended_deadline: string | null // Extended deadline if granted
  extension_requested?: boolean
  extension_granted?: boolean
  quest: QuestDetailResponse
}

/**
 * My quest response (GET /api/v1/user/quests)
 */
export interface MyQuestResponse {
  id: string // UserQuest ID (database primary key)
  user_id: string // UUID
  quest_id: string // UUID
  status: 'accepted' | 'in_progress' | 'completed' | 'abandoned' | 'ready_to_claim' | 'awaiting_final_approval' | 'expired'
  accepted_at: string // ISO 8601 datetime
  deadline: string | null // ISO 8601 datetime
  extended_deadline: string | null // Extended deadline if granted
  extension_requested?: boolean
  extension_granted?: boolean
  quest: QuestDetailResponse
  objectives_completed: number
  objectives_total: number
  completion_percentage: number // 0-100
  objectivesCount?: number // Alias for objectives_total (compatibility)
  completedObjectivesCount?: number // Alias for objectives_completed (compatibility)
}

/**
 * API Difficulty type (backend uses lowercase)
 */
export type ApiDifficulty = 'easy' | 'medium' | 'hard'

/**
 * Quest filters for GET /api/v1/quests
 * Note: difficulty can be either UI format (Apprentice/Journeyman/Expert/Master)
 * or API format (easy/medium/hard). The hook will convert to API format.
 */
export interface QuestFilters {
  category_id?: string // UUID
  difficulty?: ApiDifficulty | string // Accepts both UI and API difficulty formats
  search?: string
  limit?: number // 1-100
  offset?: number
}

/**
 * Map old frontend difficulty to API difficulty
 */
export function mapDifficultyToApi(difficulty: string | null | undefined): ApiDifficulty | undefined {
  if (!difficulty) return undefined

  const mapping: Record<string, ApiDifficulty> = {
    'Apprentice': 'easy',
    'Journeyman': 'medium',
    'Expert': 'hard',
    'Master': 'hard',
  }

  return mapping[difficulty] || (difficulty.toLowerCase() as ApiDifficulty)
}

/**
 * Map API difficulty to frontend difficulty
 */
export function mapDifficultyFromApi(difficulty: ApiDifficulty): 'Apprentice' | 'Journeyman' | 'Expert' | 'Master' {
  const mapping: Record<ApiDifficulty, 'Apprentice' | 'Journeyman' | 'Expert' | 'Master'> = {
    'easy': 'Apprentice',
    'medium': 'Journeyman',
    'hard': 'Expert',
  }

  return mapping[difficulty]
}
