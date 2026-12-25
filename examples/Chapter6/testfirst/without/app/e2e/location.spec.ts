import { expect, test } from '@playwright/test';

import { LOCATION_MAX_LENGTH, normalizeLocation } from '../src/lib/location';

test.describe('normalizeLocation', () => {
  test('同じ棚を指す表記ゆれが 1 つの表記にまとまる', () => {
    const variants = [
      'A-1 棚',
      'a-1棚',
      'A1 棚',
      'a1　棚', // 全角スペース
      'Ａ－１棚', // 全角英数字と全角ハイフン
      'A - 1 棚',
      'A_1棚',
      'A—1 棚', // em dash
      'Aー1棚', // 長音記号をハイフン代わりに使った入力
      'A-01 棚',
    ];
    for (const variant of variants) {
      expect(normalizeLocation(variant), variant).toBe('A-1 棚');
    }
  });

  test('英数字と日本語の境目に半角スペースを 1 つ入れる', () => {
    expect(normalizeLocation('B2棚')).toBe('B-2 棚');
    expect(normalizeLocation('棚B2')).toBe('棚 B-2');
    expect(normalizeLocation('第1倉庫')).toBe('第 1 倉庫');
  });

  test('日本語だけの保管場所はそのまま残す', () => {
    expect(normalizeLocation('工具箱')).toBe('工具箱');
    // 長音記号は日本語の語中では変換しない
    expect(normalizeLocation('サーバー室')).toBe('サーバー室');
  });

  test('空欄や空白だけの入力は空文字になる', () => {
    expect(normalizeLocation('')).toBe('');
    expect(normalizeLocation('   ')).toBe('');
    expect(normalizeLocation('　')).toBe('');
  });

  test('先頭のゼロだけを落とし、数値そのものは変えない', () => {
    expect(normalizeLocation('A-007 棚')).toBe('A-7 棚');
    expect(normalizeLocation('A-10 棚')).toBe('A-10 棚');
    expect(normalizeLocation('A-0 棚')).toBe('A-0 棚');
  });

  test('保存できる長さに収め、末尾に空白を残さない', () => {
    const normalized = normalizeLocation('あ'.repeat(60));
    expect(normalized.length).toBeLessThanOrEqual(LOCATION_MAX_LENGTH);
    expect(normalized).toBe(normalized.trim());
  });

  test('何度適用しても結果が変わらない', () => {
    for (const raw of ['a1棚', 'Ａ－０１　棚', '工具箱', '第1倉庫', 'あ'.repeat(60)]) {
      const once = normalizeLocation(raw);
      expect(normalizeLocation(once), raw).toBe(once);
    }
  });
});
