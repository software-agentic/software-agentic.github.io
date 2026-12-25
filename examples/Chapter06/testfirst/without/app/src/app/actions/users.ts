'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';

import { prisma } from '@/lib/db';
import { generateInitialPassword, hashPassword } from '@/lib/password';
import { requireAdmin } from '@/lib/session';

export type UserFormState = {
  error?: string;
  /** 発行した初期パスワード（管理者に一度だけ表示する） */
  issuedPassword?: { loginId: string; password: string };
  ok?: boolean;
};

const userSchema = z.object({
  loginId: z
    .string()
    .trim()
    .toLowerCase()
    .min(3, 'ログイン ID は 3 文字以上にしてください')
    .max(40, 'ログイン ID は 40 文字までです')
    .regex(/^[a-z0-9._-]+$/, 'ログイン ID は半角英数字と . _ - のみ使えます'),
  name: z.string().trim().min(1, '名前を入力してください').max(30, '名前は 30 文字までです'),
  role: z.enum(['ADMIN', 'MEMBER'], { message: '権限が不正です' }),
});

/** 利用者を追加し、初期パスワードを発行する。 */
export async function createUser(_prev: UserFormState, formData: FormData): Promise<UserFormState> {
  await requireAdmin();

  const parsed = userSchema.safeParse({
    loginId: formData.get('loginId'),
    name: formData.get('name'),
    role: formData.get('role') ?? 'MEMBER',
  });
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };

  const duplicated = await prisma.user.findUnique({ where: { loginId: parsed.data.loginId } });
  if (duplicated) return { error: `ログイン ID「${parsed.data.loginId}」は既に使われています` };

  const password = generateInitialPassword();
  await prisma.user.create({
    data: {
      ...parsed.data,
      passwordHash: await hashPassword(password),
      mustChangePassword: true,
    },
  });

  revalidatePath('/users');
  return { issuedPassword: { loginId: parsed.data.loginId, password } };
}

/** 名前・権限を変更する。 */
export async function updateUser(
  userId: string,
  _prev: UserFormState,
  formData: FormData,
): Promise<UserFormState> {
  const admin = await requireAdmin();

  const parsed = userSchema.safeParse({
    loginId: formData.get('loginId'),
    name: formData.get('name'),
    role: formData.get('role') ?? 'MEMBER',
  });
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };

  const duplicated = await prisma.user.findUnique({ where: { loginId: parsed.data.loginId } });
  if (duplicated && duplicated.id !== userId) {
    return { error: `ログイン ID「${parsed.data.loginId}」は既に使われています` };
  }
  if (admin.id === userId && parsed.data.role !== 'ADMIN') {
    return { error: '自分自身の管理者権限は外せません' };
  }
  if (parsed.data.role !== 'ADMIN' && (await isLastActiveAdmin(userId))) {
    return { error: '管理者が 0 人になるため、権限を変更できません' };
  }

  await prisma.user.update({ where: { id: userId }, data: parsed.data });
  revalidatePath('/users');
  return { ok: true };
}

/** パスワードを初期化して新しい初期パスワードを発行する。 */
export async function resetUserPassword(
  userId: string,
  _prev: UserFormState,
  _formData: FormData,
): Promise<UserFormState> {
  await requireAdmin();

  const user = await prisma.user.findUnique({ where: { id: userId } });
  if (!user) return { error: '利用者が見つかりません' };

  const password = generateInitialPassword();
  await prisma.user.update({
    where: { id: userId },
    data: { passwordHash: await hashPassword(password), mustChangePassword: true },
  });

  revalidatePath('/users');
  return { issuedPassword: { loginId: user.loginId, password } };
}

/** 利用者を有効化 / 利用停止にする（履歴を残すため削除はしない）。 */
export async function setUserActive(
  userId: string,
  active: boolean,
  _prev: UserFormState,
  _formData: FormData,
): Promise<UserFormState> {
  const admin = await requireAdmin();
  if (!active) {
    if (admin.id === userId) return { error: '自分自身は利用停止にできません' };
    if (await isLastActiveAdmin(userId)) return { error: '管理者が 0 人になるため、利用停止にできません' };
  }

  await prisma.user.update({ where: { id: userId }, data: { active } });
  revalidatePath('/users');
  return { ok: true };
}

/** 対象ユーザーが「最後の有効な管理者」かどうか。 */
async function isLastActiveAdmin(userId: string): Promise<boolean> {
  const target = await prisma.user.findUnique({ where: { id: userId } });
  if (!target || target.role !== 'ADMIN' || !target.active) return false;
  const activeAdmins = await prisma.user.count({ where: { role: 'ADMIN', active: true } });
  return activeAdmins <= 1;
}
