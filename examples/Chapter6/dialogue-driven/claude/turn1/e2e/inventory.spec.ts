import { expect, test, type Locator, type Page } from '@playwright/test';

/** Next.js のルートアナウンサーと衝突しないよう、フォームのエラー表示だけを指す。 */
function alertBox(page: Page): Locator {
  return page.locator('p[role="alert"]');
}

/** 画面下部のメインメニュー内のリンクを指す。 */
function navLink(page: Page, name: string): Locator {
  return page.getByRole('navigation', { name: 'メインメニュー' }).getByRole('link', { name: new RegExp(name) });
}

// 型番はテスト間で衝突しないようテストごとに固有の値を使う
const suffix = process.env.E2E_SUFFIX ?? String(process.pid);

async function login(page: Page, userName = '検査 花子'): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('名前').fill(userName);
  await page.getByLabel('合言葉').fill(process.env.APP_PASSWORD ?? 'test-pass');
  await page.getByRole('button', { name: 'ログイン' }).click();
  await expect(page.getByRole('link', { name: '📦 部品在庫管理' })).toBeVisible();
}

test('未ログインではログイン画面に誘導される', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: '📦 部品在庫管理' })).toBeVisible();
});

test('合言葉が違うとログインできない', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('名前').fill('誰か');
  await page.getByLabel('合言葉').fill('wrong-pass');
  await page.getByRole('button', { name: 'ログイン' }).click();
  await expect(alertBox(page)).toHaveText('合言葉が違います');
});

test('部品登録 → 入庫 → 出庫 → 履歴の一連の流れ', async ({ page }) => {
  const partNumber = `E2E-${suffix}-001`;
  await login(page);

  // 部品を登録する（初期在庫 10）
  await navLink(page, '部品を追加').click();
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('テスト用ネジ M3');
  await page.getByLabel('単価（円）').fill('25');
  await page.getByLabel('発注点').fill('5');
  await page.getByLabel('初期在庫').fill('10');
  await page.getByRole('button', { name: '登録する' }).click();

  await expect(page.getByRole('heading', { name: 'テスト用ネジ M3' })).toBeVisible();
  await expect(page.getByText('¥25 / 個')).toBeVisible();

  // 入庫 5（合計 15）
  await page.getByRole('button', { name: '入庫' }).click();
  await page.getByLabel('数量（個）').fill('5');
  await page.getByRole('button', { name: '記録する' }).click();
  await expect(page.getByRole('status')).toHaveText('登録しました。');
  await expect(page.getByText('+5', { exact: true })).toBeVisible();

  // 出庫 12（合計 3 → 発注点 5 を下回るので警告が出る）
  await page.getByRole('button', { name: '出庫' }).click();
  await page.getByLabel('数量（個）').fill('12');
  await page.getByRole('button', { name: '記録する' }).click();
  await expect(page.getByText('発注点（5個）を下回っています。発注してください。')).toBeVisible();

  // 履歴に操作者名と増減が残る
  await navLink(page, '入出庫履歴').click();
  const firstRow = page.getByRole('listitem').first();
  await expect(firstRow).toContainText('出庫');
  await expect(firstRow).toContainText('検査 花子');
  await expect(firstRow).toContainText('-12');
});

test('在庫数を超える出庫はエラーになり在庫は変わらない', async ({ page }) => {
  const partNumber = `E2E-${suffix}-002`;
  await login(page);

  await page.goto('/parts/new');
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('テスト用ヒューズ');
  await page.getByLabel('初期在庫').fill('2');
  await page.getByRole('button', { name: '登録する' }).click();

  await page.getByRole('button', { name: '出庫' }).click();
  await page.getByLabel('数量（個）').fill('3');
  await page.getByRole('button', { name: '記録する' }).click();

  await expect(alertBox(page)).toContainText('在庫が不足しています');
  await page.reload();
  await expect(page.getByText('2', { exact: true }).first()).toBeVisible();
});

test('棚卸で数え直した実数に合わせられる', async ({ page }) => {
  const partNumber = `E2E-${suffix}-003`;
  await login(page);

  await page.goto('/parts/new');
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('テスト用ワッシャー');
  await page.getByLabel('初期在庫').fill('100');
  await page.getByRole('button', { name: '登録する' }).click();

  await page.getByRole('button', { name: '棚卸' }).click();
  await page.getByLabel('実際に数えた在庫数（個）').fill('97');
  await page.getByRole('button', { name: '記録する' }).click();

  await expect(page.getByRole('status')).toHaveText('登録しました。');
  await expect(page.getByText('棚卸調整')).toBeVisible();
  await expect(page.getByText('-3', { exact: true })).toBeVisible();
});

test('型番・部品名で検索できる', async ({ page }) => {
  const partNumber = `E2E-${suffix}-004`;
  await login(page);

  await page.goto('/parts/new');
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('検索対象コンデンサ');
  await page.getByRole('button', { name: '登録する' }).click();

  await navLink(page, '在庫一覧').click();
  await page.getByLabel('部品を検索').fill(partNumber);
  await expect(page.getByRole('link', { name: new RegExp(partNumber) })).toBeVisible();
  await expect(page.getByRole('link', { name: /テスト用ネジ/ })).toHaveCount(0);
});

test('同じ型番は二重登録できない', async ({ page }) => {
  const partNumber = `E2E-${suffix}-005`;
  await login(page);

  for (const attempt of [1, 2]) {
    await page.goto('/parts/new');
    await page.getByLabel('型番').fill(partNumber);
    await page.getByLabel('部品名').fill('重複テスト部品');
    await page.getByRole('button', { name: '登録する' }).click();
    if (attempt === 2) {
      await expect(alertBox(page)).toContainText('既に登録されています');
    }
  }
});
