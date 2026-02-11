/**
 * Authentication Types
 * These replace Supabase auth types for backend JWT authentication
 */

export interface User {
  id: string
  email: string
  display_name: string | null
  roles: string[]
  created_at: string
  updated_at: string
}

export interface Session {
  access_token: string
  refresh_token: string
  token_type: string
  expires_at: number // Unix timestamp in seconds
  user: User
}

export interface AuthTokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: User
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  display_name?: string | null
}

export interface RefreshRequest {
  refresh_token: string
}
