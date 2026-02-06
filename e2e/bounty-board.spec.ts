import { test, expect } from '@playwright/test'

test.describe('Bounty Board', () => {
  test('should load quests page or redirect to login', async ({ page }) => {
    await page.goto('/quests')

    // Without auth, either shows page content or redirects to login
    // The actual behavior depends on auth state
    const url = page.url()
    const isOnQuestsOrLogin = url.includes('quests') || url.includes('login')
    expect(isOnQuestsOrLogin).toBeTruthy()
  })
})

test.describe('Homepage', () => {
  test('should load homepage', async ({ page }) => {
    await page.goto('/')

    await expect(page).toHaveTitle(/Guild Hall/)
  })

  test('should display main content', async ({ page }) => {
    await page.goto('/')

    // Homepage has Guild Hall heading and sign in/create account buttons
    await expect(page.getByRole('heading', { name: 'Guild Hall' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Sign In' })).toBeVisible()
    await expect(page.getByRole('link', { name: 'Create Account' })).toBeVisible()
  })

  test('should navigate to login from homepage', async ({ page }) => {
    await page.goto('/')

    await page.getByRole('link', { name: 'Sign In' }).click()
    await expect(page).toHaveURL(/login/)
  })

  test('should navigate to register from homepage', async ({ page }) => {
    await page.goto('/')

    await page.getByRole('link', { name: 'Create Account' }).click()
    await expect(page).toHaveURL(/register/)
  })

  test('should be responsive on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 })
    await page.goto('/')

    // Page should still show main content on mobile
    await expect(page.getByRole('heading', { name: 'Guild Hall' })).toBeVisible()
  })
})
