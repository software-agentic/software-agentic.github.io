import { prisma } from '@/lib/db';
import { normalizeLocation } from '@/lib/location';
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

/**
 * 既存の部品データの保管場所を正規形に揃える（表記統一を入れる前に登録された分の後始末）。
 *
 * @returns 書き換えた部品の件数
 */
export async function normalizeStoredLocations(): Promise<number> {
  const parts = await prisma.part.findMany({
    where: { NOT: { location: '' } },
    select: { id: true, location: true },
  });

  let updated = 0;
  for (const part of parts) {
    const normalized = normalizeLocation(part.location).slice(0, 40);
    if (normalized === part.location) continue;
    await prisma.part.update({ where: { id: part.id }, data: { location: normalized } });
    updated += 1;
  }
  return updated;
}

let normalizingLocations: Promise<number> | undefined;

/**
 * 既存データの保管場所の統一を、プロセスごとに 1 回だけ実行する。
 * 冪等なので、複数インスタンスで動いても結果は変わらない。
 */
export function ensureNormalizedLocations(): Promise<number> {
  normalizingLocations ??= normalizeStoredLocations().catch((error) => {
    // 失敗しても画面表示は続けたいので、次のアクセスで再試行できるようにして握りつぶす
    normalizingLocations = undefined;
    console.error('保管場所の表記統一に失敗しました', error);
    return 0;
  });
  return normalizingLocations;
}
