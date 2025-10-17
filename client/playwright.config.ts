import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  use: {
    baseURL: 'http://localhost:5173',
    headless: true,
    trace: 'on-first-retry',
  },
  webServer: [
    {
      // Vite (client)
      command: 'npm run dev -- --host',
      port: 5173,
      reuseExistingServer: true,
      stdout: 'pipe', stderr: 'pipe',
    },
    {
      // FastAPI (server) via venv uvicorn
      // Use bash -lc to ensure WSL path/env resolution
      command: 'bash -lc "cd ../server && ../server/.venv/bin/uvicorn app.main:app --port 8787"',
      port: 8787,
      reuseExistingServer: true,
      stdout: 'pipe', stderr: 'pipe',
    },
  ],
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
});
