import Link from 'next/link';
import { notFound } from 'next/navigation';

import { archivePart } from '@/app/actions/parts';
import { StockForm } from '@/components/stock-form';
import { SubmitButton } from '@/components/ui';
import { prisma } from '@/lib/db';
import {
  TRANSACTION_LABEL,
  formatDateTime,
  formatYen,
  signedQuantity,
  transactionBadgeClass,
} from '@/lib/format';

export const dynamic = 'force-dynamic';

export default async function PartDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<React.ReactElement> {
  const { id } = await params;
  const part = await prisma.part.findUnique({
    where: { id },
    include: { transactions: { orderBy: { createdAt: 'desc' }, take: 20 } },
  });
  if (!part) notFound();

  const isLow = part.quantity <= part.threshold;

  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <h1 className="text-lg font-bold text-slate-900">{part.name}</h1>
            <p className="text-sm text-slate-500">{part.partNumber}</p>
          </div>
          <div className="shrink-0 text-right">
            <p className={`text-3xl leading-none font-bold tabular-nums ${isLow ? 'text-red-600' : ''}`}>
              {part.quantity}
            </p>
            <p className="text-xs text-slate-500">{part.unit}</p>
          </div>
        </div>
        {isLow && (
          <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
            発注点（{part.threshold}
            {part.unit}）を下回っています。発注してください。
          </p>
        )}

        <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
          <Row label="単価" value={`${formatYen(part.unitPrice)} / ${part.unit}`} />
          <Row label="在庫金額" value={formatYen(part.unitPrice * part.quantity)} />
          <Row label="カテゴリ" value={part.category || '—'} />
          <Row label="メーカー" value={part.maker || '—'} />
          <Row label="保管場所" value={part.location || '—'} />
          <Row label="発注点" value={`${part.threshold} ${part.unit}`} />
        </dl>
        {part.note && <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm whitespace-pre-wrap">{part.note}</p>}

        <div className="mt-4 flex gap-2">
          <Link
            href={`/parts/${part.id}/edit`}
            className="tap-target flex flex-1 items-center justify-center rounded-lg border border-slate-300 text-sm font-semibold text-slate-700"
          >
            部品情報を編集
          </Link>
          <form action={archivePart.bind(null, part.id)}>
            <SubmitButton variant="danger">削除</SubmitButton>
          </form>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h2 className="mb-3 text-sm font-bold text-slate-900">入庫・出庫を記録</h2>
        <StockForm partId={part.id} unit={part.unit} unitPrice={part.unitPrice} quantity={part.quantity} />
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="mb-3 flex items-center">
          <h2 className="text-sm font-bold text-slate-900">最近の履歴</h2>
          <Link href={`/history?partId=${part.id}`} className="ml-auto text-xs text-slate-500 underline">
            すべて見る
          </Link>
        </div>
        {part.transactions.length === 0 ? (
          <p className="py-4 text-center text-sm text-slate-500">まだ履歴がありません。</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {part.transactions.map((transaction) => (
              <li key={transaction.id} className="flex items-center gap-3 py-2">
                <span
                  className={`shrink-0 rounded px-1.5 py-0.5 text-[11px] font-semibold ${transactionBadgeClass(transaction.type)}`}
                >
                  {TRANSACTION_LABEL[transaction.type] ?? transaction.type}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm text-slate-700">
                    {transaction.userName}
                    {transaction.note && ` ・ ${transaction.note}`}
                  </p>
                  <p className="text-xs text-slate-400">{formatDateTime(transaction.createdAt)}</p>
                </div>
                <div className="shrink-0 text-right">
                  <p className="font-semibold tabular-nums">
                    {signedQuantity(transaction.type, transaction.quantity)}
                  </p>
                  <p className="text-xs text-slate-400">残 {transaction.balance}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }): React.ReactElement {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="font-medium text-slate-800">{value}</dd>
    </div>
  );
}
