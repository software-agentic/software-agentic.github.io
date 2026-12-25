/**
 * 保管場所（棚番など）の表記ゆれを吸収する。
 *
 * 「A-1 棚」「a-1棚」「A1 棚」のように同じ棚が別表記で登録されるのを防ぐため、
 * 部品の登録・編集・ファイル一括登録のすべての入り口でこの関数を通す。
 * 正規形の定義と具体例は tests/location.test.ts を参照。
 */

/** 区切りとして使われうるダッシュ類（長音符 `ー` を含む）。`-` は範囲と解釈されないよう末尾に置く。 */
const DASHES = '‐‑‒–—―−ー－\\-';
/** 英数字コードを構成しうる文字。`_` `/` `.` は別体系の棚番かもしれないので区切りとしては触らない。 */
const CODE_CHARS = '0-9A-Z_/.\\-';

/** 英数字に挟まれた区切り（空白・各種ダッシュ）を半角ハイフンにまとめる。 */
const SEPARATOR = new RegExp(`(?<=[0-9A-Z])[ ${DASHES}]+(?=[0-9A-Z])`, 'g');
/** 英字ブロックと数字ブロックの境目（例: A1 → A-1）。 */
const ALPHA_DIGIT_BOUNDARY = /(?<=[A-Z])(?=[0-9])|(?<=[0-9])(?=[A-Z])/g;
/** 英字を含む英数字コードの直後に、日本語などが続く位置（例: A-1棚 → A-1 棚）。 */
const AFTER_CODE = new RegExp(`(?<=[A-Z][${CODE_CHARS}]*)(?=[^ ${CODE_CHARS}])`, 'g');
/** 英字を含む英数字コードの直前に、日本語などがある位置（例: 棚A-1 → 棚 A-1）。 */
const BEFORE_CODE = new RegExp(`(?<=[^ ${CODE_CHARS}])(?=[${CODE_CHARS}]*[A-Z])`, 'g');

/**
 * 保管場所を正規形に整える。空白のみ・空文字はそのまま空文字を返す（保管場所は任意入力のため）。
 * 冪等（何度適用しても結果は変わらない）。
 */
export function normalizeLocation(raw: string): string {
  if (!raw) return '';

  // 全角英数字・記号・空白を半角にする（日本語はそのまま）
  let value = raw.normalize('NFKC');
  // 連続する空白（タブ・改行を含む）は 1 個にまとめ、前後は落とす
  value = value.replace(/\s+/g, ' ').trim();
  if (!value) return '';

  // 英字は大文字に統一する（ロケール差を避けるため ASCII のみ変換）
  value = value.replace(/[a-z]/g, (char) => char.toUpperCase());
  value = value.replace(SEPARATOR, '-');
  value = value.replace(ALPHA_DIGIT_BOUNDARY, '-');
  // 数字ブロックの先頭のゼロを落とす（A-01 → A-1）。ゼロだけの場合は 0 を残す
  value = value.replace(/[0-9]+/g, (digits) => digits.replace(/^0+(?=[0-9])/, ''));
  value = value.replace(AFTER_CODE, ' ');
  value = value.replace(BEFORE_CODE, ' ');
  return value;
}
