import { cookies, headers } from 'next/headers';

import { prisma } from '@/lib/db';
import { SESSION_COOKIE, SESSION_MAX_AGE_SEC, createToken, readToken } from '@/lib/session-token';

/** 画面や Server Action で使うログイン中ユーザーの情報。 */
export type SessionUser = {
  id: string;
  loginId: string;
  name: string;
  role: 'ADMIN' | 'MEMBER';
  mustChangePassword: boolean;
};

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
export async function createSession(userId: string): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, await createToken(userId), {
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

/** ログイン中のユーザーを返す。未ログイン・利用停止・退職済みなら null。 */
export async function getCurrentUser(): Promise<SessionUser | null> {
  const cookieStore = await cookies();
  const userId = await readToken(cookieStore.get(SESSION_COOKIE)?.value);
  if (!userId) return null;

  const user = await prisma.user.findUnique({
    where: { id: userId },
    select: { id: true, loginId: true, name: true, role: true, active: true, mustChangePassword: true },
  });
  if (!user || !user.active) return null;

  return {
    id: user.id,
    loginId: user.loginId,
    name: user.name,
    role: user.role === 'ADMIN' ? 'ADMIN' : 'MEMBER',
    mustChangePassword: user.mustChangePassword,
  };
}

/** ログイン必須の Server Action で使う。未ログインなら例外を投げる。 */
export async function requireUser(): Promise<SessionUser> {
  const user = await getCurrentUser();
  if (!user) throw new Error('ログインが必要です');
  return user;
}

/** 管理者専用の Server Action で使う。 */
export async function requireAdmin(): Promise<SessionUser> {
  const user = await requireUser();
  if (user.role !== 'ADMIN') throw new Error('管理者のみ実行できます');
  return user;
}
