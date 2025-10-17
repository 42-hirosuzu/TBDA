import { test, expect, request } from '@playwright/test'

const API = process.env.VITE_API || 'http://localhost:8787'

test('sliders appear and mesh loads', async ({ page }) => {
  await page.goto('http://localhost:5173')
  // スライダーが3本そろって出る
  await expect(page.locator('#sliders input[type=range]')).toHaveCount(3)

  // いちど動かす
  const first = page.locator('#sliders input[type=range]').first()
  const oldVal = await first.inputValue()
  await first.fill(String(Number(oldVal) + 50))

  // /variants/.../mesh の 200 を待つ
  const resp = await page.waitForResponse(r =>
    r.url().includes('/variants/') && r.url().includes('/mesh') && r.status() === 200
  )
  expect(resp.status()).toBe(200)

  // ETag → 304 検証（APIRequestContext で直接たたく）
  const etag = resp.headers()['etag']?.replace(/"/g, '')
  expect(etag).toBeTruthy()
  const reqCtx = await request.newContext()
  const url = new URL(resp.url())
  const res304 = await reqCtx.get(url.toString(), { headers: { 'If-None-Match': `"${etag}"` } })
  expect(res304.status()).toBe(304)
})
