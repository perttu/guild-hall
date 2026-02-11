'use server'

import { redirect } from 'next/navigation'
import { cookies } from 'next/headers'

/**
 * Sign in with email and password
 * NOTE: This server action is deprecated. Use client-side API call via login-form.tsx
 * Redirects to /dashboard on success
 * @throws Error if authentication fails
 */
export async function signIn(email: string, password: string) {
  // This function is kept for backward compatibility but should not be used
  // Login is now handled client-side via the login-form.tsx component
  throw new Error('Server-side signIn is deprecated. Use client-side login form.')
}

/**
 * Sign up with email, password, and display name
 * NOTE: This server action is deprecated. Use client-side API call via register-form.tsx
 * @throws Error if registration fails
 */
export async function signUp(email: string, password: string, displayName: string) {
  // This function is kept for backward compatibility but should not be used
  // Registration is now handled client-side via the register-form.tsx component
  throw new Error('Server-side signUp is deprecated. Use client-side register form.')
}

/**
 * Sign out the current user
 * Clears tokens from localStorage (handled client-side)
 * Redirects to /login after signing out
 */
export async function signOut() {
  // Since we're using localStorage for tokens (client-side only),
  // server-side signOut just redirects to login
  // The actual token clearing happens in the client-side logout handler
  redirect('/login')
}

/**
 * Send a password reset email
 * NOTE: Password reset not yet implemented for backend auth
 * @throws Error if request fails
 */
export async function resetPassword(email: string) {
  throw new Error('Password reset not yet implemented for backend authentication.')
}

/**
 * Update user password (used after clicking reset link)
 * NOTE: Password update not yet implemented for backend auth
 * @throws Error if update fails
 */
export async function updatePassword(newPassword: string) {
  throw new Error('Password update not yet implemented for backend authentication.')
}

/**
 * Sign in with OAuth provider (Google or Apple)
 * NOTE: OAuth not yet implemented for backend auth
 * @throws Error if OAuth initiation fails
 */
export async function signInWithOAuth(provider: 'google' | 'apple') {
  throw new Error('OAuth authentication not yet implemented for backend authentication.')
}

/**
 * Get the current authenticated user from the server
 * NOTE: With backend auth, user data comes from JWT tokens in localStorage (client-side)
 * Returns null since server doesn't have access to localStorage
 */
export async function getUser() {
  // Server-side user retrieval not supported with localStorage-based auth
  // User data should be retrieved from auth context on client side
  return null
}

/**
 * Get the current session from the server
 * NOTE: With backend auth, session data comes from JWT tokens in localStorage (client-side)
 * Returns null since server doesn't have access to localStorage
 */
export async function getSession() {
  // Server-side session retrieval not supported with localStorage-based auth
  // Session data should be retrieved from auth context on client side
  return null
}
