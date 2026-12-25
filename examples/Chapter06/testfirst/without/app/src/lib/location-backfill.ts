import { prisma } from '@/lib/db';
import { normalizeLocation } from '@/lib/location';

/**
 * 既存の部品データの保管場所を正規表記に揃える。
 *
 * 正規化は冪等なので起動のたびに実行しても安全（2 回目以降は更新 0 件）。
 * 保管場所の種類だけを取り出して照合するため、部品数が増えても問い合わせ回数は増えない。
 *
 * @returns 表記を書き換えた部品の件数
 */
export async function normalizeStoredLocations(): Promise<number> {
  const locations = await prisma.part.findMany({ distinct: ['location'], select: { location: true } });

  let updated = 0;
  for (const { location } of locations) {
    const normalized = normalizeLocation(location);
    if (normalized === location) continue;
    const { count } = await prisma.part.updateMany({ where: { location }, data: { location: normalized } });
    updated += count;
  }
  return updated;
}
