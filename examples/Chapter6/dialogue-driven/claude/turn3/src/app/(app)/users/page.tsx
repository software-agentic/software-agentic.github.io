import Link from 'next/link';
import { redirect } from 'next/navigation';

import { CreateUserForm, UserRow } from '@/components/user-admin';
import { prisma } from '@/lib/db';
import { getCurrentUser } from '@/lib/session';

export const dynamic = 'force-dynamic';

export default async function UsersPage(): Promise<React.ReactElement> {
  const currentUser = await getCurrentUser();
  if (!currentUser) redirect('/login');
  if (currentUser.role !== 'ADMIN') {
    return (
      <div className="flex flex-col gap-4">
        <Link href="/" className="text-sm text-slate-500">
          ← 在庫一覧
        </Link>
        <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          この画面は管理者のみ利用できます。
        </p>
      </div>
    );
  }

  const users = await prisma.user.findMany({
    orderBy: [{ active: 'desc' }, { role: 'asc' }, { name: 'asc' }],
    select: {
      id: true,
      loginId: true,
      name: true,
      role: true,
      active: true,
      mustChangePassword: true,
      lastLoginAt: true,
      _count: { select: { transactions: true } },
    },
  });

  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>
      <h1 className="text-lg font-bold text-slate-900">利用者の管理</h1>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h2 className="mb-3 text-sm font-bold text-slate-900">利用者を追加</h2>
        <CreateUserForm />
      </section>

      <section className="flex flex-col gap-2">
        <h2 className="text-sm font-bold text-slate-900">登録済みの利用者（{users.length} 人）</h2>
        {users.map((user) => (
          <UserRow
            key={user.id}
            user={{
              id: user.id,
              loginId: user.loginId,
              name: user.name,
              role: user.role === 'ADMIN' ? 'ADMIN' : 'MEMBER',
              active: user.active,
              mustChangePassword: user.mustChangePassword,
              lastLoginAt: user.lastLoginAt ? user.lastLoginAt.toISOString() : null,
              transactionCount: user._count.transactions,
            }}
            isSelf={user.id === currentUser.id}
          />
        ))}
      </section>

      <p className="text-xs text-slate-500">
        利用者を削除する代わりに「利用停止」にします。過去の入出庫履歴に残った操作者名はそのまま保持されます。
      </p>
    </div>
  );
}
