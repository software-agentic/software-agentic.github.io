import { expect, test, type Locator, type Page } from '@playwright/test';

const suffix = process.env.E2E_SUFFIX ?? String(process.pid);

function alertBox(page: Page): Locator {
  return page.locator('p[role="alert"]');
}

async function login(page: Page, loginId: string, password: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('ログイン ID').fill(loginId);
  await page.getByLabel('パスワード').fill(password);
  await page.getByRole('button', { name: 'ログイン' }).click();
  // 成功（ヘッダー表示）か失敗（エラー表示）が確定するまで待つ
  await expect(userMenuButton(page).or(alertBox(page)).first()).toBeVisible();
}

function userMenuButton(page: Page): Locator {
  return page.getByRole('button', { name: 'ユーザーメニュー' });
}

async function openUserMenu(page: Page): Promise<void> {
  await userMenuButton(page).click();
}

async function logout(page: Page): Promise<void> {
  await openUserMenu(page);
  await page.getByRole('menuitem', { name: 'ログアウト' }).click();
  await expect(page).toHaveURL(/\/login$/);
}

test('ログイン ID とパスワードが正しいときだけログインできる', async ({ page }) => {
  await login(page, 'member', 'wrong-password');
  await expect(alertBox(page)).toHaveText('ログイン ID またはパスワードが違います');

  await login(page, 'no-such-user', 'member1234');
  await expect(alertBox(page)).toHaveText('ログイン ID またはパスワードが違います');

  await login(page, 'member', 'member1234');
  await expect(page.getByRole('link', { name: '📦 部品在庫管理' })).toBeVisible();
});

test('入出庫の記録者にログイン中のユーザー名が自動で入る', async ({ page }) => {
  const partNumber = `AUTH-${suffix}-001`;
  await login(page, 'member', 'member1234');

  await page.goto('/parts/new');
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('記録者テスト部品');
  await page.getByLabel('初期在庫').fill('5');
  await page.getByRole('button', { name: '登録する' }).click();

  // 操作者名を入力する欄はどこにも無い
  await expect(page.getByLabel('名前')).toHaveCount(0);

  await page.getByRole('button', { name: '出庫' }).click();
  await page.getByLabel('数量（個）').fill('2');
  await page.getByRole('button', { name: '記録する' }).click();
  await expect(page.getByRole('status')).toHaveText('登録しました。');

  await page.goto('/history');
  const firstRow = page.getByRole('listitem').first();
  await expect(firstRow).toContainText('一般 花子');

  // 別のユーザーで操作すると、その人の名前が残る
  await logout(page);
  await login(page, 'admin', 'admin1234');
  await page.goto(`/?q=${partNumber}`);
  await page.getByRole('link', { name: new RegExp(partNumber) }).click();
  await page.getByRole('button', { name: '入庫' }).click();
  await page.getByLabel('数量（個）').fill('3');
  await page.getByRole('button', { name: '記録する' }).click();
  await expect(page.getByRole('status')).toHaveText('登録しました。');

  await page.goto('/history');
  await expect(page.getByRole('listitem').first()).toContainText('管理 太郎');
});

test('一般ユーザーは利用者の管理画面を使えない', async ({ page }) => {
  await login(page, 'member', 'member1234');

  await openUserMenu(page);
  await expect(page.getByRole('menuitem', { name: '利用者を管理' })).toHaveCount(0);

  await page.goto('/users');
  await expect(alertBox(page)).toContainText('管理者のみ利用できます');
});

test('管理者が利用者を追加し、本人が初期パスワードを変更して使い始められる', async ({ page }) => {
  const loginId = `user${suffix}`.toLowerCase().slice(0, 20);
  const newPassword = 'newpass-1234';
  await login(page, 'admin', 'admin1234');

  await openUserMenu(page);
  await page.getByRole('menuitem', { name: '利用者を管理' }).click();
  await page.getByLabel('ログイン ID').fill(loginId);
  await page.getByLabel('名前').fill('新入 三郎');
  await page.getByRole('button', { name: '追加する' }).click();

  const issued = page.getByRole('status').filter({ hasText: '初期パスワードを発行しました' });
  await expect(issued).toBeVisible();
  const initialPassword = (await issued.locator('code').nth(1).innerText()).trim();
  expect(initialPassword.length).toBeGreaterThan(6);

  // 追加された利用者でログインすると、パスワード変更画面に誘導される
  await logout(page);
  await login(page, loginId, initialPassword);
  await expect(page).toHaveURL(/\/settings\/password$/);
  await expect(alertBox(page)).toContainText('初期パスワードのままです');

  await page.getByLabel('現在のパスワード').fill(initialPassword);
  // 必須マーク（*）まで含めて名前が付くため、確認欄と区別するには完全一致で指定する
  await page.getByLabel('新しいパスワード*', { exact: true }).fill(newPassword);
  await page.getByLabel('新しいパスワード（確認）').fill(newPassword);
  await page.getByRole('button', { name: '変更する' }).click();
  await expect(page.getByRole('status')).toContainText('パスワードを変更しました');

  // 新しいパスワードでログインでき、記録者として名前が残る
  await logout(page);
  await login(page, loginId, initialPassword);
  await expect(alertBox(page)).toHaveText('ログイン ID またはパスワードが違います');
  await login(page, loginId, newPassword);
  await expect(page.getByRole('link', { name: '📦 部品在庫管理' })).toBeVisible();
});

test('利用停止にした利用者はログインできない', async ({ page }) => {
  const loginId = `stop${suffix}`.toLowerCase().slice(0, 20);
  await login(page, 'admin', 'admin1234');

  await page.goto('/users');
  await page.getByLabel('ログイン ID').fill(loginId);
  await page.getByLabel('名前').fill('停止 四郎');
  await page.getByRole('button', { name: '追加する' }).click();
  const issued = page.getByRole('status').filter({ hasText: '初期パスワードを発行しました' });
  const initialPassword = (await issued.locator('code').nth(1).innerText()).trim();

  await page.getByTestId(`user-${loginId}`).getByRole('button', { name: '編集' }).click();
  await page.getByRole('button', { name: '利用停止にする' }).click();
  await expect(page.getByTestId(`user-${loginId}`).getByText('利用停止')).toBeVisible();

  await logout(page);
  await login(page, loginId, initialPassword);
  await expect(alertBox(page)).toHaveText('ログイン ID またはパスワードが違います');
});

test('最後の管理者は権限を外せない', async ({ page }) => {
  await login(page, 'admin', 'admin1234');
  await page.goto('/users');

  await page.getByTestId('user-admin').getByRole('button', { name: '編集' }).click();
  await page.getByTestId('user-admin').getByLabel('権限').selectOption('MEMBER');
  await page.getByTestId('user-admin').getByRole('button', { name: '保存する' }).click();
  await expect(alertBox(page)).toContainText('自分自身の管理者権限は外せません');
});
