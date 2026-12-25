import { defineConfig, devices } from '@playwright/test';

const PORT = 3210;

export default defineConfig({
  testDir: './e2e',
  // テスト用 DB の作成とテストユーザーの用意
  globalSetup: './e2e/global-setup.ts',
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${PORT}`,
    // 主な利用シーンがスマホなのでモバイルビューポートで検証する
    ...devices['iPhone 13'],
  },
  webServer: {
    command: `npx prisma migrate deploy && npm run build && npx next start -p ${PORT}`,
    url: `http://localhost:${PORT}/api/health`,
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
    env: {
      DATABASE_URL: 'file:./e2e.db',
      SESSION_SECRET: 'test-secret-test-secret-test-secret',
    },
  },
});
