// セッショントークンの署名・検証。
// Middleware（Edge ランタイム）と Server Component の両方から使うため、
// Node.js 固有 API ではなく Web Crypto API を使う。

export const SESSION_COOKIE = 'pi_session';
export const SESSION_MAX_AGE_SEC = 60 * 60 * 24 * 30; // 30 日

function secret(): string {
  const value = process.env.SESSION_SECRET;
  if (!value) {
    if (process.env.NODE_ENV === 'production') {
      throw new Error('SESSION_SECRET が設定されていません');
    }
    return 'dev-only-insecure-secret';
  }
  return value;
}

function toBase64Url(bytes: ArrayBuffer): string {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replaceAll('+', '-')
    .replaceAll('/', '_')
    .replaceAll('=', '');
}

async function sign(payload: string): Promise<string> {
  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(secret()),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign'],
  );
  return toBase64Url(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(payload)));
}

/** 長さに依存しない比較（タイミング攻撃対策）。 */
function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

/** 共有パスワードを検証する。 */
export function verifyPassword(input: string): boolean {
  return safeEqual(input, process.env.APP_PASSWORD ?? 'parts');
}

/** 「表示名 + 発行時刻」に HMAC 署名を付けたトークンを作る。 */
export async function createToken(userName: string): Promise<string> {
  const payload = `${encodeURIComponent(userName)}.${Date.now()}`;
  return `${payload}.${await sign(payload)}`;
}

/** トークンを検証し、有効なら表示名を返す。無効なら null。 */
export async function readToken(raw: string | undefined): Promise<string | null> {
  if (!raw) return null;

  const lastDot = raw.lastIndexOf('.');
  if (lastDot < 0) return null;
  const payload = raw.slice(0, lastDot);
  const signature = raw.slice(lastDot + 1);
  if (!safeEqual(signature, await sign(payload))) return null;

  const [name, issuedAt] = payload.split('.');
  if (!name || !issuedAt) return null;
  if (Date.now() - Number(issuedAt) > SESSION_MAX_AGE_SEC * 1000) return null;

  try {
    return decodeURIComponent(name);
  } catch {
    return null;
  }
}
