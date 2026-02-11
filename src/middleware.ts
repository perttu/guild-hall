import { NextResponse, type NextRequest } from 'next/server'
import { decodeJwt, isTokenExpired } from '@/lib/auth/jwt-utils'

export async function middleware(request: NextRequest) {
  // Get access token from cookie or header
  const token = request.cookies.get('access_token')?.value ||
    request.headers.get('Authorization')?.replace('Bearer ', '')

  // Decode and validate token
  const isAuthenticated = token && !isTokenExpired(token)
  const payload = token ? decodeJwt(token) : null
  const userRoles = payload?.roles || []

  // Build returnUrl from current path
  const returnUrl = encodeURIComponent(
    request.nextUrl.pathname + request.nextUrl.search
  )

  // Protect dashboard routes
  if (request.nextUrl.pathname.startsWith('/dashboard')) {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }
  }

  // Protect my-quests routes
  if (request.nextUrl.pathname.startsWith('/my-quests')) {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }
  }

  // Protect profile route
  if (request.nextUrl.pathname === '/profile') {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }
  }

  // Protect settings routes
  if (request.nextUrl.pathname.startsWith('/settings')) {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }
  }

  // Protect notifications route
  if (request.nextUrl.pathname === '/notifications') {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }
  }

  // Protect GM routes - require GM or admin role
  if (request.nextUrl.pathname.startsWith('/gm')) {
    if (!isAuthenticated) {
      return NextResponse.redirect(
        new URL(`/login?returnUrl=${returnUrl}`, request.url)
      )
    }

    // Check if user has GM or admin role
    const hasGMAccess = userRoles.includes('gm') || userRoles.includes('admin')

    if (!hasGMAccess) {
      return NextResponse.redirect(new URL('/dashboard', request.url))
    }
  }

  // Redirect authenticated users away from auth pages
  if (isAuthenticated && (
    request.nextUrl.pathname === '/login' ||
    request.nextUrl.pathname === '/register'
  )) {
    // Respect returnUrl if provided, otherwise default to dashboard
    const requestedReturnUrl = request.nextUrl.searchParams.get('returnUrl')
    const redirectTo = requestedReturnUrl?.startsWith('/')
      ? requestedReturnUrl
      : '/dashboard'
    return NextResponse.redirect(new URL(redirectTo, request.url))
  }

  return NextResponse.next()
}

export const config = {
  matcher: [
    '/dashboard/:path*',
    '/gm/:path*',
    '/my-quests/:path*',
    '/profile',
    '/settings/:path*',
    '/notifications',
    '/login',
    '/register',
  ],
}
