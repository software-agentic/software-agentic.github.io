import Link from 'next/link';

import { prisma } from '@/lib/db';
import {
  TRANSACTION_LABEL,
  formatDateTime,
  signedQuantity,
  transactionBadgeClass,
} from '@/lib/format';

export const dynamic = 'force-dynamic';

const PAGE_SIZE = 50;

export default async function HistoryPage({
  searchParams,
}: {
  searchParams: Promise<{ partId?: string; type?: string; page?: string }>;
}): Promise<React.ReactElement> {
  const { partId = '', type = '', page = '1' } = await searchParams;
  const currentPage = Math.max(1, Number(page) || 1);

  const where = {
    ...(partId ? { partId } : {}),
    ...(type === 'IN' || type === 'OUT' || type === 'ADJUST' ? { type } : {}),
  };

  const [transactions, total, part] = await Promise.all([
    prisma.transaction.findMany({
      where,
      include: { part: { select: { id: true, name: true, partNumber: true, unit: true } } },
      orderBy: { createdAt: 'desc' },
      skip: (currentPage - 1) * PAGE_SIZE,
      take: PAGE_SIZE,
    }),
    prisma.transaction.count({ where }),
    partId ? prisma.part.findUnique({ where: { id: partId }, select: { name: true } }) : null,
  ]);

  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const buildHref = (overrides: Record<string, string>): string => {
    const query = new URLSearchParams({ ...(partId && { partId }), ...(type && { type }), ...overrides });
    return `/history?${query.toString()}`;
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2">
        <h1 className="text-lg font-bold text-slate-900">入出庫履歴</h1>
        <a
          href={`/api/history.csv?${new URLSearchParams({ ...(partId && { partId }), ...(type && { type }) }).toString()}`}
          className="ml-auto rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700"
        >
          CSV 出力
        </a>
      </div>

      {part && (
        <p className="rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-700">
          「{part.name}」で絞り込み中 ・{' '}
          <Link href="/history" className="underline">
            解除
          </Link>
        </p>
      )}

      <div className="flex gap-2 text-sm">
        {[
          { value: '', label: 'すべて' },
          { value: 'IN', label: '入庫' },
          { value: 'OUT', label: '出庫' },
          { value: 'ADJUST', label: '棚卸' },
        ].map((tab) => (
          <Link
            key={tab.value || 'all'}
            href={`/history?${new URLSearchParams({ ...(partId && { partId }), ...(tab.value && { type: tab.value }) }).toString()}`}
            className={`rounded-full px-3 py-1.5 ${type === tab.value ? 'bg-slate-900 text-white' : 'border border-slate-300 bg-white text-slate-600'}`}
          >
            {tab.label}
          </Link>
        ))}
      </div>

      {transactions.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
          履歴がありません。
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {transactions.map((transaction) => (
            <li key={transaction.id}>
              <Link
                href={`/parts/${transaction.part.id}`}
                className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm active:bg-slate-50"
              >
                <span
                  className={`shrink-0 rounded px-1.5 py-0.5 text-[11px] font-semibold ${transactionBadgeClass(transaction.type)}`}
                >
                  {TRANSACTION_LABEL[transaction.type] ?? transaction.type}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold text-slate-900">{transaction.part.name}</p>
                  <p className="truncate text-xs text-slate-500">
                    {transaction.userName}
                    {transaction.note && ` ・ ${transaction.note}`}
                  </p>
                  <p className="text-xs text-slate-400">{formatDateTime(transaction.createdAt)}</p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="font-bold tabular-nums">
                    {signedQuantity(transaction.type, transaction.quantity)}
                    <span className="ml-0.5 text-xs font-normal text-slate-500">{transaction.part.unit}</span>
                  </p>
                  <p className="text-xs text-slate-400">残 {transaction.balance}</p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {lastPage > 1 && (
        <div className="flex items-center justify-between text-sm">
          {currentPage > 1 ? (
            <Link href={buildHref({ page: String(currentPage - 1) })} className="underline">
              ← 前へ
            </Link>
          ) : (
            <span />
          )}
          <span className="text-slate-500">
            {currentPage} / {lastPage}
          </span>
          {currentPage < lastPage ? (
            <Link href={buildHref({ page: String(currentPage + 1) })} className="underline">
              次へ →
            </Link>
          ) : (
            <span />
          )}
        </div>
      )}
    </div>
  );
}
