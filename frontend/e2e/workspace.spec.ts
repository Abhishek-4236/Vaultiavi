import { expect, test } from '@playwright/test'

test('workspace navigation, intake validation, collections and search', async ({ page }) => {
  const email = `workspace-${Date.now()}@example.test`
  const password = 'Workspace-test-password-2026'
  await page.goto('/register')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Good to see you.' })).toBeVisible()
  await expect(page.getByText('API connected')).toBeVisible()

  await page.getByLabel('Public content URL').fill('http://127.0.0.1/private')
  await page.getByRole('button', { name: 'Analyze', exact: true }).click()
  await expect(page.getByLabel('Public content URL')).toHaveValue('http://127.0.0.1/private')
  await page.getByRole('button', { name: 'Save and analyze' }).click()
  await expect(page.getByRole('alert')).toBeVisible()

  await page.getByRole('link', { name: 'Collections' }).click()
  await page.getByLabel('Collection name').fill('Research notes')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Research notes' })).toBeVisible()
  await page.getByRole('link', { name: 'AI search' }).click()
  await page.getByLabel('Ask your vault').fill('Find research notes')
  await page.getByRole('button', { name: 'Ask my vault' }).click()
  await expect(page.locator('.ask-results')).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.goto('/dashboard')
  await expect(page).toHaveURL(/\/login$/)
})

test('uploaded video reaches a saved analysis', async ({ page }) => {
  const clip = process.env.VAULTA_TEST_UPLOAD_PATH
  test.skip(!clip, 'Set VAULTA_TEST_UPLOAD_PATH to a test video and configure Gemini and FFmpeg.')
  const email = `upload-${Date.now()}@example.test`
  await page.goto('/register')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill('Workspace-test-password-2026')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill('Workspace-test-password-2026')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Analyze content' }).first().click()
  await page.getByRole('button', { name: 'Upload a file' }).click()
  await page.getByLabel('Choose a video file').setInputFiles(clip!)
  await page.getByLabel(/Give it a name/).fill('Integration test video')
  await page.getByRole('button', { name: 'Upload and analyze' }).click()
  await expect(page).toHaveURL(/\/videos\/\d+$/, { timeout: 180_000 })
  await expect(page.getByRole('heading', { name: 'Integration test video' })).toBeVisible()
})
