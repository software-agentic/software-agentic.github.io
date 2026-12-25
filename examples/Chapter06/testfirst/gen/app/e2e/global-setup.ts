import { execFileSync } from 'node:child_process';
import path from 'node:path';

import { PrismaClient } from '@prisma/client';

import { hashPassword } from '../src/lib/password';

/** テスト用 DB にマイグレーションを適用し、固定のテストユーザーを用意する。 */
export default async function globalSetup(): Promise<void> {
  const root = path.join(__dirname, '..');
  const databaseUrl = `file:${path.join(root, 'prisma', 'e2e.db')}`;

  execFileSync('npx', ['prisma', 'migrate', 'deploy'], {
    cwd: root,
    env: { ...process.env, DATABASE_URL: databaseUrl },
    stdio: 'ignore',
  });

  const prisma = new PrismaClient({ datasources: { db: { url: databaseUrl } } });
  try {
    const users = [
      { loginId: 'admin', name: '管理 太郎', role: 'ADMIN', password: 'admin1234' },
      { loginId: 'member', name: '一般 花子', role: 'MEMBER', password: 'member1234' },
    ];
    for (const { password, ...user } of users) {
      const passwordHash = await hashPassword(password);
      await prisma.user.upsert({
        where: { loginId: user.loginId },
        update: { ...user, passwordHash, active: true, mustChangePassword: false },
        create: { ...user, passwordHash, mustChangePassword: false },
      });
    }
  } finally {
    await prisma.$disconnect();
  }
}
