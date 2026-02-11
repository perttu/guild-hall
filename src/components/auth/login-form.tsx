'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useRouter, useSearchParams } from 'next/navigation'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { OAuthButtons } from './oauth-buttons'
import { loginSchema, type LoginFormData } from './auth-form-schema'
import { validateReturnUrl } from '@/lib/auth/pending-action'
import apiClient, { setTokens, handleApiError } from '@/services/api-client'
import { useAuth } from '@/contexts/auth-context'
import type { AuthTokenResponse } from '@/lib/types/auth'

export function LoginForm() {
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const router = useRouter()
  const searchParams = useSearchParams()
  const { refreshAuth } = useAuth()

  // Get and validate returnUrl from query params
  const returnUrl = validateReturnUrl(searchParams.get('returnUrl'))

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
  })

  const onSubmit = async (data: LoginFormData) => {
    setIsLoading(true)
    setError(null)

    try {
      const response = await apiClient.post<AuthTokenResponse>('/auth/login', {
        email: data.email,
        password: data.password,
      })

      const { access_token, refresh_token } = response.data

      // Store tokens in localStorage
      setTokens(access_token, refresh_token)

      // Refresh auth context to load user
      await refreshAuth()

      // Redirect to return URL
      router.push(returnUrl)
      router.refresh()
    } catch (err) {
      const { message } = handleApiError(err)
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Card className="w-full max-w-md border-0 bg-transparent shadow-none">
      <CardHeader className="space-y-1">
        <CardTitle className="text-2xl font-bold text-foreground">Sign in</CardTitle>
        <CardDescription className="text-foreground/80">
          Enter your email and password to sign in to your account
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <OAuthButtons />

        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t border-foreground/20" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-background/60 px-2 text-foreground/70">
              Or continue with
            </span>
          </div>
        </div>

        <form
          onSubmit={handleSubmit(onSubmit)}
          className="space-y-4"
          action="#"
          method="POST"
        >
          <div className="space-y-2">
            <Label htmlFor="email" className="text-foreground font-medium">Email</Label>
            <Input
              id="email"
              type="email"
              placeholder="name@example.com"
              {...register('email')}
              disabled={isLoading}
            />
            {errors.email && (
              <p className="text-sm text-destructive">{errors.email.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label htmlFor="password" className="text-foreground font-medium">Password</Label>
              <Link
                href="/reset-password"
                className="text-sm text-foreground/70 hover:text-primary"
              >
                Forgot password?
              </Link>
            </div>
            <Input
              id="password"
              type="password"
              {...register('password')}
              disabled={isLoading}
            />
            {errors.password && (
              <p className="text-sm text-destructive">{errors.password.message}</p>
            )}
          </div>

          {error && (
            <div className="text-sm text-destructive bg-destructive/10 p-3 rounded">
              {error}
            </div>
          )}

          <Button type="submit" className="w-full" disabled={isLoading}>
            {isLoading ? 'Signing in...' : 'Sign in'}
          </Button>
        </form>

        <div className="text-center text-sm text-foreground/80">
          Don&#39;t have an account?{' '}
          <Link
            href={returnUrl !== '/dashboard' ? `/register?returnUrl=${encodeURIComponent(returnUrl)}` : '/register'}
            className="text-primary font-medium hover:underline"
          >
            Sign up
          </Link>
        </div>
      </CardContent>
    </Card>
  )
}
