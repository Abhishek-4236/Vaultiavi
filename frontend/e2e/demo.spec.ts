import { expect, test } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import { resolve } from 'node:path'

const screenshots = resolve(process.cwd(), '../docs/frontend-screenshots/real-flow')

test('real account, upload, collection, ask and logout', async ({ page }) => {
  await mkdir(screenshots, { recursive: true })
  const email = `vault-demo-${Date.now()}@example.test`
  const password = 'VaultAvi-demo-pass-2026!'
  const shot = async (name: string) => {
    await expect(page.locator('[data-sonner-toast]')).toHaveCount(0, { timeout: 15_000 })
    await page.screenshot({ path: resolve(screenshots, `${name}.png`), fullPage: true })
  }
  await page.goto('/register')
  await expect(page.getByRole('heading', { name: 'Create your account' })).toBeVisible()
  await shot('01-register')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in to VaultAvi' })).toBeVisible()
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  await expect(page.getByRole('heading', { name: 'Good to see you.' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Good to see you.' })).toBeVisible()
  await shot('02-dashboard')
  await page.getByRole('link', { name: 'Analyze content' }).first().click()
  await expect(page.getByRole('heading', { name: 'Analyze content' })).toBeVisible()
  await shot('03-add-video')
  await page.getByRole('button', { name: 'Upload a file' }).click()
  // Create a local test clip. It contains only a generated color animation.
  const encoded = await page.evaluate(async () => {
    const canvas = document.createElement('canvas')
    canvas.width = 320; canvas.height = 180
    const context = canvas.getContext('2d')!
    const stream = canvas.captureStream(10)
    const recorder = new MediaRecorder(stream, { mimeType: 'video/webm' })
    const chunks: Blob[] = []
    recorder.ondataavailable = (event) => { if (event.data.size) chunks.push(event.data) }
    const finished = new Promise<string>((resolve) => {
      recorder.onstop = () => {
        const reader = new FileReader()
        reader.onload = () => resolve(String(reader.result).split(',')[1])
        reader.readAsDataURL(new Blob(chunks, { type: 'video/webm' }))
      }
    })
    recorder.start()
    for (let i = 0; i < 10; i++) {
      context.fillStyle = `hsl(${i * 30} 60% 45%)`
      context.fillRect(0, 0, 320, 180)
      await new Promise((resolve) => setTimeout(resolve, 100))
    }
    recorder.stop(); stream.getTracks().forEach((track) => track.stop())
    return finished
  })
  await page.getByLabel(/Give it a name/).fill('Browser demo clip')
  await page.getByLabel('Choose a video file').setInputFiles(process.env.VAULTA_TEST_UPLOAD_PATH || { name: 'demo.webm', mimeType: 'video/webm', buffer: Buffer.from(encoded, 'base64') })
  await page.getByRole('button', { name: 'Upload and analyze' }).click()
  await expect.poll(async () => {
    if (/\/videos\//.test(page.url())) return 'result'
    if (await page.locator('.job-failed').count()) return 'failed'
    if (await page.getByRole('alert').count()) return 'error'
    return 'processing'
  }, { timeout: 120_000 }).toMatch(/result|failed|error/)
  if (process.env.VAULTA_TEST_UPLOAD_PATH) await expect(page).toHaveURL(/\/videos\/\d+$/)
  await shot(/\/videos\//.test(page.url()) ? '04-video-result' : '04-processing-status')
  if (!/\/videos\//.test(page.url())) console.log('Video processing:', await page.locator('.job-failed, [role="alert"]').allTextContents())
  if (process.env.VAULTA_TEST_VIDEO_URL) {
    await page.getByRole('link', { name: 'Analyze content' }).first().click()
    await page.getByRole('button', { name: 'Content URL' }).click()
    await page.getByLabel('Public content URL').fill(process.env.VAULTA_TEST_VIDEO_URL)
    await page.getByRole('button', { name: 'Save and analyze' }).click()
    await expect(page).toHaveURL(/\/videos\/\d+$/, { timeout: 180_000 })
    await expect(page.getByRole('heading', { name: 'Processing checks' })).toBeVisible()
    await shot('04b-link-result')
    const resource = page.locator('.resource-card a').first()
    if (await resource.count()) {
      await resource.click()
      await expect(page).toHaveURL(/\/resources\/\d+$/)
      await shot('04c-resource-detail')
    }
  }
  await page.getByRole('link', { name: 'Collections' }).click()
  await page.getByLabel('Collection name').fill(`Demo collection ${Date.now()}`)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.getByText(/Demo collection/)).toBeVisible()
  await shot('05-collections')
  await page.getByRole('link', { name: 'AI search' }).click()
  await page.getByLabel('Ask your vault').fill('Find Browser demo clip')
  await page.getByRole('button', { name: 'Ask my vault' }).click()
  await expect(page.locator('.ask-results')).toBeVisible({ timeout: 60_000 })
  if (process.env.VAULTA_TEST_UPLOAD_PATH) await expect(page.locator('.ask-results').getByText('Browser demo clip', { exact: true }).first()).toBeVisible()
  await shot('06-ask')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await shot('07-logout')
  await page.goto('/vault')
  await expect(page).toHaveURL(/\/login$/)
})
