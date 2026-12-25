import { cookies, headers } from 'next/headers';

import { SESSION_COOKIE, SESSION_MAX_AGE_SEC, createToken, readToken } from '@/lib/session-token';

export { verifyPassword } from '@/lib/session-token';

/**
 * HTTPS 経由のアクセスかどうか。
 * Railway ではロードバランサが x-forwarded-proto を付けるので、それを見て Secure 属性を決める。
 * （http の localhost で本番ビルドを動かしたときに Cookie が保存されない問題を避ける）
 */
async function isHttps(): Promise<boolean> {
  const headerList = await headers();
  return (headerList.get('x-forwarded-proto') ?? '').split(',')[0]?.trim() === 'https';
}

/** ログイン状態を表す Cookie を発行する。 */
export async function createSession(userName: string): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, await createToken(userName), {
    httpOnly: true,
    sameSite: 'lax',
    secure: await isHttps(),
    path: '/',
    maxAge: SESSION_MAX_AGE_SEC,
  });
}

export async function destroySession(): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.delete(SESSION_COOKIE);
}

/** ログイン中のユーザー名を返す。未ログイン・改ざん・期限切れなら null。 */
export async function getCurrentUser(): Promise<string | null> {
  const cookieStore = await cookies();
  return readToken(cookieStore.get(SESSION_COOKIE)?.value);
}

/** ログイン必須の Server Action で使う。未ログインなら例外を投げる。 */
export async function requireUser(): Promise<string> {
  const user = await getCurrentUser();
  if (!user) throw new Error('ログインが必要です');
  return user;
}
