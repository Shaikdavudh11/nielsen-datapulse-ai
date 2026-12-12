import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 2,
  timeout: 30_000,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3100",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "desktop-chromium",
      use: { browserName: "chromium", viewport: { width: 1440, height: 1000 } },
    },
    {
      name: "mobile-chromium",
      use: {
        browserName: "chromium",
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
  webServer: [
    {
      command:
        "../backend/.venv/bin/uvicorn datapulse.main:create_app --factory --host 127.0.0.1 --port 8001 --no-access-log",
      url: "http://127.0.0.1:8001/health/ready",
      env: {
        DATAPULSE_ENVIRONMENT: "test",
        DATAPULSE_LOG_LEVEL: "WARNING",
        DATAPULSE_CORS_ORIGINS: '["http://127.0.0.1:3100"]',
      },
      reuseExistingServer: false,
    },
    {
      command: "npm run build && npm start -- --port 3100",
      url: "http://127.0.0.1:3100",
      env: { NEXT_PUBLIC_API_BASE_URL: "http://127.0.0.1:8001" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
