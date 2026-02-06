import { test, expect } from '@playwright/test'

test.describe('Authentication', () => {
  test('should display login page', async ({ page }) => {
    await page.goto('/login')

    await expect(page).toHaveTitle(/Guild Hall/)
    // Check for form elements
    await expect(page.getByLabel('Email')).toBeVisible()
    await expect(page.getByLabel('Password')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Sign in' })).toBeVisible()
  })

  test('should display register page', async ({ page }) => {
    await page.goto('/register')

    // Check for register page elements
    await expect(page.getByLabel('Email')).toBeVisible()
    await expect(page.getByLabel('Password', { exact: true })).toBeVisible()
    await expect(page.getByLabel('Confirm Password')).toBeVisible()
    await expect(page.getByRole('button', { name: /sign up|create|register/i })).toBeVisible()
  })

  test('should show validation error for empty form submission', async ({ page }) => {
    await page.goto('/login')

    // Click sign in without filling form
    await page.getByRole('button', { name: /sign in/i }).click()

    // Form should still be visible (not submitted due to validation)
    await expect(page.getByLabel('Email')).toBeVisible()
  })

  test('should navigate between login and register', async ({ page }) => {
    await page.goto('/login')

    // Find link to register - text says "Sign up"
    const registerLink = page.getByRole('link', { name: /sign up/i })
    await expect(registerLink).toBeVisible()
    await registerLink.click()
    await expect(page).toHaveURL(/register/)
  })

  test('should display password reset page', async ({ page }) => {
    await page.goto('/reset-password')

    await expect(page.getByLabel('Email')).toBeVisible()
    await expect(page.getByRole('button', { name: /reset|send/i })).toBeVisible()
  })

  test('should navigate from login to reset password', async ({ page }) => {
    await page.goto('/login')

    const forgotLink = page.getByRole('link', { name: /forgot password/i })
    await expect(forgotLink).toBeVisible()
    await forgotLink.click()
    await expect(page).toHaveURL(/reset-password/)
  })
})
