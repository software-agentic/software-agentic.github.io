import { prisma } from '@/lib/db';
import { hashPassword } from '@/lib/password';

export const INITIAL_ADMIN_LOGIN_ID = (process.env.INITIAL_ADMIN_LOGIN_ID ?? 'admin').toLowerCase();
const INITIAL_ADMIN_PASSWORD = process.env.INITIAL_ADMIN_PASSWORD ?? 'admin1234';

/**
 * 利用者が 1 人もいなければ、最初の管理者を作る。
 * デプロイ直後に誰もログインできなくなるのを防ぐための仕組みで、
 * 初回ログイン後にパスワード変更を必須にしている。
 *
 * @returns 今回作成した場合は true
 */
export async function ensureInitialAdmin(): Promise<boolean> {
  const count = await prisma.user.count();
  if (count > 0) return false;

  await prisma.user.create({
    data: {
      loginId: INITIAL_ADMIN_LOGIN_ID,
      name: '管理者',
      passwordHash: await hashPassword(INITIAL_ADMIN_PASSWORD),
      role: 'ADMIN',
      mustChangePassword: true,
    },
  });
  return true;
}

