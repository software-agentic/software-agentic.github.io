'use server';

import { redirect } from 'next/navigation';
import { z } from 'zod';

import { ensureInitialAdmin } from '@/lib/bootstrap';
import { prisma } from '@/lib/db';
import { PASSWORD_MIN_LENGTH, hashPassword, verifyPassword } from '@/lib/password';
import { createSession, destroySession, requireUser } from '@/lib/session';

export type FormState = { error?: string; ok?: boolean };

const loginSchema = z.object({
  loginId: z.string().trim().min(1, 'ログイン ID を入力してください').max(40),
  password: z.string().min(1, 'パスワードを入力してください').max(200),
  next: z.string().optional(),
});

/** ログイン試行の連続失敗を抑えるための簡易カウンタ（プロセス内）。 */
const attempts = new Map<string, { count: number; firstAt: number }>();
const ATTEMPT_WINDOW_MS = 5 * 60 * 1000;
const ATTEMPT_LIMIT = 10;

function isLockedOut(loginId: string): boolean {
  const entry = attempts.get(loginId);
  if (!entry) return false;
  if (Date.now() - entry.firstAt > ATTEMPT_WINDOW_MS) {
    attempts.delete(loginId);
    return false;
  }
  return entry.count >= ATTEMPT_LIMIT;
}

function recordFailure(loginId: string): void {
  const entry = attempts.get(loginId);
  if (!entry || Date.now() - entry.firstAt > ATTEMPT_WINDOW_MS) {
    attempts.set(loginId, { count: 1, firstAt: Date.now() });
    return;
  }
  entry.count += 1;
}

export async function login(_prev: FormState, formData: FormData): Promise<FormState> {
  const parsed = loginSchema.safeParse({
    loginId: formData.get('loginId'),
    password: formData.get('password'),
    next: formData.get('next'),
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };
  }

  const loginId = parsed.data.loginId.toLowerCase();
  if (isLockedOut(loginId)) {
    return { error: 'ログインの失敗が続いたため、しばらく待ってからやり直してください' };
  }

  // 利用者が 1 人もいない状態（初回デプロイ直後）なら初期管理者を用意する
  await ensureInitialAdmin();

  const user = await prisma.user.findUnique({ where: { loginId } });
  // 存在しない ID でも同じメッセージ・同程度の処理時間になるようダミー検証を行う
  const matched = user
    ? await verifyPassword(parsed.data.password, user.passwordHash)
    : await verifyPassword(parsed.data.password, `scrypt$${'00'.repeat(16)}$${'00'.repeat(64)}`);

  if (!user || !matched || !user.active) {
    recordFailure(loginId);
    return { error: 'ログイン ID またはパスワードが違います' };
  }

  attempts.delete(loginId);
  await prisma.user.update({ where: { id: user.id }, data: { lastLoginAt: new Date() } });
  await createSession(user.id);

  if (user.mustChangePassword) redirect('/settings/password');

  // オープンリダイレクト防止のため、自サイト内の相対パスのみ許可する
  const next = parsed.data.next;
  redirect(next && next.startsWith('/') && !next.startsWith('//') ? next : '/');
}

export async function logout(): Promise<void> {
  await destroySession();
  redirect('/login');
}

const changePasswordSchema = z
  .object({
    currentPassword: z.string().min(1, '現在のパスワードを入力してください'),
    newPassword: z
      .string()
      .min(PASSWORD_MIN_LENGTH, `新しいパスワードは ${PASSWORD_MIN_LENGTH} 文字以上にしてください`)
      .max(200),
    confirmPassword: z.string(),
  })
  .refine((value) => value.newPassword === value.confirmPassword, {
    message: '確認用のパスワードが一致しません',
  })
  .refine((value) => value.newPassword !== value.currentPassword, {
    message: '現在と違うパスワードにしてください',
  });

/** ログイン中のユーザーが自分のパスワードを変更する。 */
export async function changePassword(_prev: FormState, formData: FormData): Promise<FormState> {
  const sessionUser = await requireUser();
  const parsed = changePasswordSchema.safeParse({
    currentPassword: formData.get('currentPassword'),
    newPassword: formData.get('newPassword'),
    confirmPassword: formData.get('confirmPassword'),
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };
  }

  const user = await prisma.user.findUnique({ where: { id: sessionUser.id } });
  if (!user || !(await verifyPassword(parsed.data.currentPassword, user.passwordHash))) {
    return { error: '現在のパスワードが違います' };
  }

  await prisma.user.update({
    where: { id: user.id },
    data: { passwordHash: await hashPassword(parsed.data.newPassword), mustChangePassword: false },
  });

  return { ok: true };
}
