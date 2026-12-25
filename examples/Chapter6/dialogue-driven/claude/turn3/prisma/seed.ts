import { PrismaClient } from '@prisma/client';

import { hashPassword } from '../src/lib/password';

const prisma = new PrismaClient();

const parts = [
  {
    partNumber: 'RC0603FR-0710KL',
    name: 'チップ抵抗 10kΩ',
    category: '抵抗',
    maker: 'YAGEO',
    unitPrice: 3,
    unit: '個',
    quantity: 480,
    threshold: 100,
    location: 'A-1 棚',
  },
  {
    partNumber: 'GRM188R71H104KA93D',
    name: 'セラミックコンデンサ 0.1µF',
    category: 'コンデンサ',
    maker: 'ムラタ',
    unitPrice: 6,
    unit: '個',
    quantity: 60,
    threshold: 100,
    location: 'A-2 棚',
  },
  {
    partNumber: 'XHP-4',
    name: 'XH コネクタ ハウジング 4P',
    category: 'コネクタ',
    maker: 'JST',
    unitPrice: 12,
    unit: '個',
    quantity: 150,
    threshold: 30,
    location: 'B-1 棚',
  },
  {
    partNumber: 'T18D',
    name: 'はんだこて先 D 型',
    category: '工具',
    maker: 'HAKKO',
    unitPrice: 980,
    unit: '本',
    quantity: 4,
    threshold: 2,
    location: '工具箱',
    note: '交換したら出庫を記録すること',
  },
];

const users = [
  { loginId: 'admin', name: '管理者', role: 'ADMIN', password: 'admin1234' },
  { loginId: 'yamada', name: '山田 太郎', role: 'MEMBER', password: 'yamada1234' },
  { loginId: 'suzuki', name: '鈴木 花子', role: 'MEMBER', password: 'suzuki1234' },
];

async function main(): Promise<void> {
  let systemUserId: string | undefined;
  for (const user of users) {
    const created = await prisma.user.upsert({
      where: { loginId: user.loginId },
      update: {},
      create: {
        loginId: user.loginId,
        name: user.name,
        role: user.role,
        passwordHash: await hashPassword(user.password),
        mustChangePassword: true,
      },
    });
    systemUserId ??= created.id;
  }
  console.log(`利用者を用意しました（${users.map((user) => `${user.loginId}/${user.password}`).join(', ')}）`);

  for (const part of parts) {
    const created = await prisma.part.upsert({
      where: { partNumber: part.partNumber },
      update: {},
      create: part,
    });
    const existing = await prisma.transaction.count({ where: { partId: created.id } });
    if (existing === 0 && created.quantity > 0) {
      await prisma.transaction.create({
        data: {
          partId: created.id,
          type: 'IN',
          quantity: created.quantity,
          unitPrice: created.unitPrice,
          balance: created.quantity,
          userId: systemUserId,
          userName: '管理者',
          note: '初期データ',
        },
      });
    }
  }
  console.log(`シードデータを投入しました（部品 ${parts.length} 件）`);
}

main()
  .catch((error: unknown) => {
    console.error(error);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
