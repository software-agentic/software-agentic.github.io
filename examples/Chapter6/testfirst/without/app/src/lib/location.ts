/** 保管場所として保存できる最大文字数。 */
export const LOCATION_MAX_LENGTH = 40;

/** 画面やテンプレートで案内する正規表記の例。 */
export const LOCATION_PLACEHOLDER = 'A-3 棚';

/** ハイフンとして扱う記号（NFKC で半角化されないものを含む）。 */
const DASH_LIKE = /[‐‑‒–—―−]/g;

/** 英数字に挟まれたときだけハイフン扱いにする記号（「サーバー室」を壊さないため）。 */
const DASH_LIKE_BETWEEN_ALNUM = /(?<=[0-9A-Za-z])[ー_](?=[0-9A-Za-z])/g;

const NON_ASCII = '[^\\u0000-\\u007F]';

/**
 * 保管場所の表記ゆれを吸収して 1 つの正規表記に揃える。
 *
 * 「A-1 棚」「a-1棚」「A1 棚」「Ａ－０１　棚」はすべて「A-1 棚」になる。
 * 具体的には次を統一する。
 * - 全角英数字・全角記号（NFKC 正規化）
 * - 英字の大文字小文字
 * - ハイフンに見える記号と、その前後の空白
 * - 英字と数字の境目のハイフン（"A1" → "A-1"）
 * - 数字の先頭のゼロ（"A-01" → "A-1"）
 * - 英数字と日本語の境目の半角スペース（"A-1棚" → "A-1 棚"）
 *
 * 何度適用しても結果が変わらない（冪等）ため、保存時にも既存データの一括変換にも使える。
 */
export function normalizeLocation(raw: string): string {
  const text = (raw ?? '').normalize('NFKC').trim();
  if (!text) return '';

  const normalized = text
    // ハイフンに見える記号を半角ハイフンへ統一する
    .replace(DASH_LIKE, '-')
    .replace(DASH_LIKE_BETWEEN_ALNUM, '-')
    // 英字は大文字に揃える
    .toUpperCase()
    // 空白は半角 1 個にまとめ、ハイフンの前後の空白は取り除く（"A - 1" → "A-1"）
    .replace(/\s+/g, ' ')
    .replace(/ *- */g, '-')
    // 英字と数字の境目にハイフンを補う（"A1" → "A-1"、"1A" → "1-A"）
    .replace(/([A-Z])(\d)/g, '$1-$2')
    .replace(/(\d)([A-Z])/g, '$1-$2')
    // 数字の先頭のゼロを落とす（"A-01" → "A-1"。"A-10" や "A-0" はそのまま）
    .replace(/(?<![0-9A-Z])0+(\d)/g, '$1')
    // 英数字と日本語の境目に半角スペースを 1 個入れる（"A-1棚" → "A-1 棚"）
    .replace(new RegExp(`([0-9A-Z])(${NON_ASCII})`, 'g'), '$1 $2')
    .replace(new RegExp(`(${NON_ASCII})([0-9A-Z])`, 'g'), '$1 $2');

  // 長すぎる入力は保存できる長さに切り詰め、末尾に空白が残らないようにする
  return normalized.slice(0, LOCATION_MAX_LENGTH).trim();
}
