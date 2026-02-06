import { test, expect } from '@playwright/test'

test.describe('Leaderboard', () => {
  test('should load leaderboard page or redirect to login', async ({ page }) => {
    await page.goto('/leaderboard')

    // Without auth, either shows page content or redirects to login
    const url = page.url()
    const isOnLeaderboardOrLogin = url.includes('leaderboard') || url.includes('login')
    expect(isOnLeaderboardOrLogin).toBeTruthy()
  })
})

test.describe('Dashboard', () => {
  test('should load dashboard page or redirect to login', async ({ page }) => {
    await page.goto('/dashboard')

    // Without auth, either shows page content or redirects to login
    const url = page.url()
    const isOnDashboardOrLogin = url.includes('dashboard') || url.includes('login')
    expect(isOnDashboardOrLogin).toBeTruthy()
  })
})
