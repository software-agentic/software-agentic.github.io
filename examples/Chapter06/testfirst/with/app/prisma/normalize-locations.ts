// 既存の部品データの保管場所を正規形（例: 「A-1 棚」）に揃える一回限りの整備スクリプト。
// アプリ起動後の初回アクセスでも自動で実行されるが、手元の DB を揃えたいときはこれを直接動かす。
//   npm run db:normalize-locations
import { PrismaClient } from '@prisma/client';

import { normalizeLocation } from '../src/lib/location';

const prisma = new PrismaClient();

async function main(): Promise<void> {
  const parts = await prisma.part.findMany({
    where: { NOT: { location: '' } },
    select: { id: true, partNumber: true, location: true },
  });

  let updated = 0;
  for (const part of parts) {
    const normalized = normalizeLocation(part.location).slice(0, 40);
    if (normalized === part.location) continue;
    await prisma.part.update({ where: { id: part.id }, data: { location: normalized } });
    console.info(`${part.partNumber}: 「${part.location}」→「${normalized}」`);
    updated += 1;
  }
  console.info(`保管場所を統一しました（${updated} / ${parts.length} 件を書き換え）`);
}

main()
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  })
  .finally(() => prisma.$disconnect());
