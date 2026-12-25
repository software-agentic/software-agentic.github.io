import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import { normalizeLocation } from '../src/lib/location';

/**
 * 保管場所の表記ゆれを吸収する `normalizeLocation` の受け入れ条件（レビュー済み・確定版）。
 *
 * 【正規形の定義】
 *  1. 前後の空白を除去し、連続する空白（全角空白・タブを含む）は 1 個にまとめる。
 *  2. 全角の英数字・記号は半角にする（例: Ａ１ → A1）。日本語（漢字・かな）は変換しない。
 *  3. 英字は大文字に統一する（例: a-1 → A-1）。
 *  4. 英数字どうしの区切りに使われた各種ダッシュ（‐ – — − ー －）と空白は半角ハイフン `-` に統一する。
 *     ※ 英数字に挟まれていない `ー` は長音符として扱い、変換しない（例: サーバー棚）。
 *     ※ `_` `/` `.` は別の棚番体系の可能性があるため変換しない（今回報告された問題の範囲外）。
 *  5. 英字ブロックと数字ブロックの境目にはハイフンを補う（例: A1 → A-1）。
 *  6. 数字ブロックの先頭のゼロは落とす（例: A-01 → A-1）。
 *  7. 英数字コードと日本語の場所名の間は半角スペース 1 個にする（例: A-1棚 → A-1 棚）。
 *  8. 空文字・空白のみの入力は空文字を返す（保管場所は任意入力のため）。
 *
 * 「A-1 棚」を正規形に選んだのは、既存データ（prisma/seed.ts）と入力欄の
 * プレースホルダ（src/components/part-form.tsx の「A-3 棚」）がこの表記だから。
 */

describe('normalizeLocation: 課題として挙がった表記ゆれ', () => {
  test('「A-1 棚」「a-1棚」「A1 棚」は同じ「A-1 棚」になる', () => {
    assert.equal(normalizeLocation('A-1 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('a-1棚'), 'A-1 棚');
    assert.equal(normalizeLocation('A1 棚'), 'A-1 棚');
  });

  test('前後の空白は落とす', () => {
    assert.equal(normalizeLocation('  A-1 棚  '), 'A-1 棚');
    assert.equal(normalizeLocation('\tA-1 棚\n'), 'A-1 棚');
  });

  test('入力が無い場合は空文字のまま', () => {
    assert.equal(normalizeLocation(''), '');
    assert.equal(normalizeLocation('   '), '');
    assert.equal(normalizeLocation('　'), '');
  });
});

describe('normalizeLocation: 大文字小文字', () => {
  test('英字は大文字に統一する', () => {
    assert.equal(normalizeLocation('a-1 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('A-1 棚'), 'A-1 棚');
  });

  test('枝番の英字も大文字にする（A-1-b と A-1-B は同じ場所とみなす）', () => {
    assert.equal(normalizeLocation('A-1-b'), 'A-1-B');
    assert.equal(normalizeLocation('a-1-B 棚'), 'A-1-B 棚');
  });
});

describe('normalizeLocation: 全角半角', () => {
  test('全角英数字は半角にする', () => {
    assert.equal(normalizeLocation('Ａ－１ 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('Ａ１棚'), 'A-1 棚');
  });

  test('全角空白は半角空白として扱う', () => {
    assert.equal(normalizeLocation('A-1　棚'), 'A-1 棚');
  });

  test('日本語部分は変換しない（漢字・ひらがな・カタカナはそのまま）', () => {
    assert.equal(normalizeLocation('工具箱'), '工具箱');
    assert.equal(normalizeLocation('予備'), '予備');
  });
});

describe('normalizeLocation: スペース', () => {
  test('連続した空白は 1 個にまとめる', () => {
    assert.equal(normalizeLocation('A-1   棚'), 'A-1 棚');
    assert.equal(normalizeLocation('工具  箱'), '工具 箱');
  });

  test('英数字コードと日本語の場所名の間は半角スペース 1 個にする', () => {
    assert.equal(normalizeLocation('A-1棚'), 'A-1 棚');
    assert.equal(normalizeLocation('B-2 棚'), 'B-2 棚');
  });

  test('英数字コードの中の空白は区切り記号としてハイフンにする', () => {
    assert.equal(normalizeLocation('A 1 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('A 1'), 'A-1');
  });
});

describe('normalizeLocation: ハイフンの有無と種類', () => {
  test('ハイフンが無い場合は英字と数字の間に補う', () => {
    assert.equal(normalizeLocation('A1'), 'A-1');
    assert.equal(normalizeLocation('A1棚'), 'A-1 棚');
    assert.equal(normalizeLocation('AB12 棚'), 'AB-12 棚');
  });

  test('各種のダッシュ・長音記号は半角ハイフンに統一する', () => {
    for (const dash of ['-', '‐', '‑', '–', '—', '−', 'ー', '－']) {
      assert.equal(normalizeLocation(`A${dash}1 棚`), 'A-1 棚', `区切り: ${dash}`);
    }
  });

  test('英数字に挟まれていない長音符は長音符のまま残す', () => {
    assert.equal(normalizeLocation('サーバー棚'), 'サーバー棚');
    assert.equal(normalizeLocation('A-1 サーバー棚'), 'A-1 サーバー棚');
  });

  test('アンダースコア・スラッシュ・ドットは変換しない（別の棚番体系の可能性があるため）', () => {
    assert.equal(normalizeLocation('A_1 棚'), 'A_1 棚');
    assert.equal(normalizeLocation('a/1棚'), 'A/1 棚');
  });

  test('ハイフンの重複や前後の空白は 1 個のハイフンにまとめる', () => {
    assert.equal(normalizeLocation('A -- 1 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('A - 1棚'), 'A-1 棚');
  });

  test('3 階層以上の棚番もハイフン区切りで揃える', () => {
    assert.equal(normalizeLocation('a1-2-3棚'), 'A-1-2-3 棚');
  });
});

describe('normalizeLocation: 数字の桁揃え', () => {
  test('先頭のゼロは落とす（A-01 と A-1 は同じ棚とみなす）', () => {
    assert.equal(normalizeLocation('A-01 棚'), 'A-1 棚');
    assert.equal(normalizeLocation('A-001棚'), 'A-1 棚');
  });

  test('ゼロだけの数字は 0 として残す', () => {
    assert.equal(normalizeLocation('A-00 棚'), 'A-0 棚');
  });

  test('2 桁以上の番号はそのまま', () => {
    assert.equal(normalizeLocation('A-10 棚'), 'A-10 棚');
  });
});

describe('normalizeLocation: 「棚」以外の場所名', () => {
  test('英数字コードを含まない場所名は表記だけ整えて内容は変えない', () => {
    assert.equal(normalizeLocation('工具箱'), '工具箱');
    assert.equal(normalizeLocation(' 事務所 '), '事務所');
  });

  test('「棚」以外の場所名でもコードの正規化ルールは同じ', () => {
    assert.equal(normalizeLocation('b2引き出し'), 'B-2 引き出し');
    assert.equal(normalizeLocation('ｃ３ ロッカー'), 'C-3 ロッカー');
    assert.equal(normalizeLocation('A1 ケース'), 'A-1 ケース');
  });

  test('数字だけを含む日本語の場所名にはハイフンを入れない', () => {
    assert.equal(normalizeLocation('第２倉庫'), '第2倉庫');
    assert.equal(normalizeLocation('2階 倉庫'), '2階 倉庫');
  });

  test('語順は入れ替えない（「棚 A-1」を「A-1 棚」に直したりはしない）', () => {
    assert.equal(normalizeLocation('棚 a-1'), '棚 A-1');
  });
});

describe('normalizeLocation: 関数としての性質', () => {
  test('冪等である（2 回適用しても結果が変わらない）', () => {
    const inputs = [
      'a-1棚',
      'A1 棚',
      'Ａ－０１　棚',
      '工具 箱',
      'サーバー棚',
      '第２倉庫',
      '',
      '   ',
      'b2引き出し',
    ];
    for (const input of inputs) {
      const once = normalizeLocation(input);
      assert.equal(normalizeLocation(once), once, `冪等でない: ${JSON.stringify(input)}`);
    }
  });

  test('正規形の入力はそのまま返る', () => {
    for (const value of ['A-1 棚', 'B-2 棚', 'A-1-B 棚', '工具箱', '第2倉庫', '']) {
      assert.equal(normalizeLocation(value), value);
    }
  });

  test('表記ゆれの一覧が 1 つの正規形に集約される', () => {
    const variants = ['A-1 棚', 'a-1棚', 'A1 棚', 'Ａ－１ 棚', 'a 1 棚', 'A-01棚', 'A—1　棚', ' a1棚 '];
    const normalized = new Set(variants.map((v) => normalizeLocation(v)));
    assert.deepEqual([...normalized], ['A-1 棚']);
  });

  test('別の棚は別の表記のまま（過剰に丸めない）', () => {
    const distinct = ['A-1 棚', 'A-2 棚', 'B-1 棚', 'A-11 棚', 'A-1-2 棚', '工具箱'];
    const normalized = new Set(distinct.map((v) => normalizeLocation(v)));
    assert.equal(normalized.size, distinct.length);
  });
});
