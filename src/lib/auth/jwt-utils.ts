/**
 * JWT Utility Functions
 * Helper functions for JWT token validation and decoding
 */

interface JwtPayload {
  exp: number // Expiration time in seconds since epoch
  sub: string // Subject (user_id)
  email: string
  roles?: string[]
  [key: string]: unknown
}

/**
 * Convert Base64URL to standard Base64
 * JWT uses Base64URL encoding which replaces + with -, / with _, and removes padding
 */
function base64UrlToBase64(base64url: string): string {
  // Replace Base64URL chars with standard Base64 chars
  let base64 = base64url.replace(/-/g, '+').replace(/_/g, '/')

  // Add padding if needed (Base64 strings should be multiples of 4)
  const padding = base64.length % 4
  if (padding) {
    base64 += '='.repeat(4 - padding)
  }

  return base64
}

/**
 * Decode JWT token without verification
 * WARNING: This does not verify the signature - only use for client-side checks
 */
export function decodeJwt(token: string): JwtPayload | null {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return null

    const payload = parts[1]
    // Convert Base64URL to standard Base64 before decoding
    const base64 = base64UrlToBase64(payload)
    const decoded = JSON.parse(atob(base64))
    return decoded as JwtPayload
  } catch {
    return null
  }
}

/**
 * Check if JWT token is expired
 * @param token - JWT token string
 * @param bufferSeconds - Number of seconds before expiry to consider token expired (default: 60)
 * @returns true if token is expired or will expire within buffer time
 */
export function isTokenExpired(token: string, bufferSeconds = 60): boolean {
  const payload = decodeJwt(token)
  if (!payload || !payload.exp) return true

  const now = Math.floor(Date.now() / 1000) // Current time in seconds
  const expiresAt = payload.exp

  return now >= expiresAt - bufferSeconds
}

/**
 * Get token expiration timestamp in milliseconds
 */
export function getTokenExpiration(token: string): number | null {
  const payload = decodeJwt(token)
  if (!payload || !payload.exp) return null

  return payload.exp * 1000 // Convert to milliseconds
}
