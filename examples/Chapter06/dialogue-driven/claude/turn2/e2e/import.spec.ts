import ExcelJS from 'exceljs';
import { expect, test, type Locator, type Page } from '@playwright/test';

const suffix = process.env.E2E_SUFFIX ?? String(process.pid);

function alertBox(page: Page): Locator {
  return page.locator('p[role="alert"]');
}

async function login(page: Page, userName = '一括 太郎'): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('名前').fill(userName);
  await page.getByLabel('合言葉').fill(process.env.APP_PASSWORD ?? 'test-pass');
  await page.getByRole('button', { name: 'ログイン' }).click();
  await expect(page.getByRole('link', { name: '📦 部品在庫管理' })).toBeVisible();
}

/** Excel ファイル（.xlsx）をその場で組み立てる。 */
async function buildXlsx(rows: string[][]): Promise<Buffer> {
  const workbook = new ExcelJS.Workbook();
  const sheet = workbook.addWorksheet('部品リスト');
  rows.forEach((row) => sheet.addRow(row));
  return Buffer.from(await workbook.xlsx.writeBuffer());
}

async function upload(page: Page, name: string, buffer: Buffer, mimeType: string): Promise<void> {
  await page.goto('/parts/import');
  await page.getByLabel(/Excel/).setInputFiles({ name, mimeType, buffer });
  await page.getByRole('button', { name: '内容を確認する' }).click();
}

test('Excel ファイルから複数の部品をまとめて登録できる', async ({ page }) => {
  const prefix = `XLSX-${suffix}`;
  await login(page);

  const buffer = await buildXlsx([
    ['型番', '部品名', 'カテゴリ', 'メーカー', '単価', '単位', '在庫数', '発注点', '保管場所', '備考'],
    [`${prefix}-001`, 'ネジ M3x10', 'ネジ', 'ミスミ', '12', '本', '500', '100', 'A-1 棚', ''],
    [`${prefix}-002`, 'ナット M3', 'ネジ', 'ミスミ', '8', '個', '300', '50', 'A-2 棚', 'まとめ買い'],
    [`${prefix}-003`, 'ワッシャー M3', 'ネジ', '', '5', '個', '0', '20', '', ''],
  ]);

  await upload(page, 'parts.xlsx', buffer, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');

  await expect(page.getByText('新規登録：3 件')).toBeVisible();
  await page.getByRole('button', { name: '3 件を登録する' }).click();

  await expect(page.getByRole('status')).toContainText('新規登録 3 件');

  // 登録結果と入庫履歴を確認する
  await page.goto(`/?q=${prefix}`);
  await expect(page.getByRole('link', { name: new RegExp(`${prefix}-001`) })).toContainText('500');
  await expect(page.getByRole('link', { name: new RegExp(`${prefix}-002`) })).toContainText('¥8 / 個');

  await page.goto('/history');
  const firstRow = page.getByRole('listitem').first();
  await expect(firstRow).toContainText('ファイルから一括登録');
  await expect(firstRow).toContainText('一括 太郎');
});

test('見出しの表記ゆれと「¥1,200」形式の単価を読み取れる', async ({ page }) => {
  const prefix = `ALIAS-${suffix}`;
  await login(page);

  const buffer = await buildXlsx([
    ['品番', '品名', '分類', '製造元', '単価（円）', '単位', '数量', '最低在庫', '棚番', 'メモ'],
    [`${prefix}-001`, 'はんだこて', '工具', 'HAKKO', '¥12,800', '台', '2', '1', '工具箱', ''],
  ]);

  await upload(page, 'parts.xlsx', buffer, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  await page.getByRole('button', { name: '1 件を登録する' }).click();
  await expect(page.getByRole('status')).toContainText('新規登録 1 件');

  await page.goto(`/?q=${prefix}`);
  await page.getByRole('link', { name: new RegExp(`${prefix}-001`) }).click();
  await expect(page.getByText('¥12,800 / 台')).toBeVisible();
  await expect(page.getByText('工具箱')).toBeVisible();
});

test('Shift_JIS の CSV も文字化けせずに取り込める', async ({ page }) => {
  const prefix = `SJIS-${suffix}`;
  await login(page);

  // Excel が既定で書き出す Shift_JIS の CSV を模す
  const csv = `型番,部品名,単価,在庫数\r\n${prefix}-001,絶縁テープ 黒,180,12\r\n`;
  await upload(page, 'parts.csv', Buffer.from(encodeShiftJis(csv)), 'text/csv');
  await page.getByRole('button', { name: '1 件を登録する' }).click();
  await expect(page.getByRole('status')).toContainText('新規登録 1 件');

  await page.goto(`/?q=${prefix}`);
  await expect(page.getByRole('link', { name: /絶縁テープ 黒/ })).toBeVisible();
});

test('必須列が無いファイルは取り込まない', async ({ page }) => {
  await login(page);

  const buffer = await buildXlsx([
    ['部品名', '単価'],
    ['名前だけの部品', '100'],
  ]);
  await upload(page, 'parts.xlsx', buffer, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');

  await expect(alertBox(page)).toContainText('「型番」の列が見つかりません');
});

test('不正な行はエラーとして知らせ、正しい行だけ登録する', async ({ page }) => {
  const prefix = `MIX-${suffix}`;
  await login(page);

  const buffer = await buildXlsx([
    ['型番', '部品名', '単価', '在庫数'],
    [`${prefix}-001`, '正しい部品', '100', '10'],
    ['', '型番が無い部品', '100', '1'],
    [`${prefix}-002`, '', '100', '1'],
    [`${prefix}-003`, '単価が文字', 'たかい', '1'],
    [`${prefix}-001`, 'ファイル内で重複', '100', '1'],
  ]);
  await upload(page, 'parts.xlsx', buffer, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');

  await expect(page.getByText('新規登録：1 件')).toBeVisible();
  await expect(page.getByText('取り込めない行：4 件')).toBeVisible();
  await page.locator('summary').filter({ hasText: '取り込めない行を確認する' }).click();
  await expect(page.getByText('3 行目：型番が空です')).toBeVisible();
  await expect(page.getByText(/6 行目：.*重複/)).toBeVisible();

  await page.getByRole('button', { name: '1 件を登録する' }).click();
  await expect(page.getByRole('status')).toContainText('新規登録 1 件');
});

test('既存の型番は部品情報だけ更新され、在庫数は変わらない', async ({ page }) => {
  const partNumber = `UPD-${suffix}-001`;
  await login(page);

  // 先に 1 件登録して在庫を 7 にしておく
  await page.goto('/parts/new');
  await page.getByLabel('型番').fill(partNumber);
  await page.getByLabel('部品名').fill('更新前の名前');
  await page.getByLabel('単価（円）').fill('50');
  await page.getByLabel('初期在庫').fill('7');
  await page.getByRole('button', { name: '登録する' }).click();
  await expect(page.getByRole('heading', { name: '更新前の名前' })).toBeVisible();

  const buffer = await buildXlsx([
    ['型番', '部品名', '単価', '在庫数'],
    [partNumber, '更新後の名前', '80', '999'],
  ]);
  await upload(page, 'parts.xlsx', buffer, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');

  await expect(page.getByText('情報更新（型番が既にある部品）：1 件')).toBeVisible();
  await page.getByRole('button', { name: '1 件を登録する' }).click();
  await expect(page.getByRole('status')).toContainText('情報更新 1 件');

  await page.goto(`/?q=${partNumber}`);
  await page.getByRole('link', { name: new RegExp(partNumber) }).click();
  await expect(page.getByRole('heading', { name: '更新後の名前' })).toBeVisible();
  await expect(page.getByText('¥80 / 個')).toBeVisible();
  // 在庫数は 7 のまま（999 にはならない）
  await expect(page.getByText('在庫金額')).toBeVisible();
  await expect(page.getByText('¥560')).toBeVisible();
});

/** Node には Shift_JIS エンコーダーが無いため、必要最小限の変換表で自前エンコードする。 */
function encodeShiftJis(text: string): Uint8Array {
  const bytes: number[] = [];
  const decoder = new TextDecoder('shift_jis');
  for (const char of text) {
    const code = char.codePointAt(0) ?? 0;
    if (code < 0x80) {
      bytes.push(code);
      continue;
    }
    // 2 バイトの候補を総当たりし、デコード結果が一致するものを採用する
    let found = false;
    for (let lead = 0x81; lead <= 0xef && !found; lead += 1) {
      for (let trail = 0x40; trail <= 0xfc && !found; trail += 1) {
        if (trail === 0x7f) continue;
        if (decoder.decode(new Uint8Array([lead, trail])) === char) {
          bytes.push(lead, trail);
          found = true;
        }
      }
    }
    if (!found) throw new Error(`Shift_JIS に変換できない文字: ${char}`);
  }
  return new Uint8Array(bytes);
}
