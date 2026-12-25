import Link from 'next/link';

import { SearchForm } from '@/components/search-form';
import { prisma } from '@/lib/db';
import { formatYen } from '@/lib/format';
import { normalizeLocation } from '@/lib/location';

export const dynamic = 'force-dynamic';

export default async function PartsPage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string; filter?: string }>;
}): Promise<React.ReactElement> {
  const { q = '', filter = '' } = await searchParams;
  const keyword = q.trim();
  // 「a-1棚」のような表記で検索されても、保存済みの「A-1 棚」を見つけられるようにする
  const locationKeyword = normalizeLocation(keyword);

  const parts = await prisma.part.findMany({
    where: {
      archived: false,
      ...(keyword
        ? {
            OR: [
              { name: { contains: keyword } },
              { partNumber: { contains: keyword } },
              { category: { contains: keyword } },
              { maker: { contains: keyword } },
              { location: { contains: keyword } },
              ...(locationKeyword && locationKeyword !== keyword
                ? [{ location: { contains: locationKeyword } }]
                : []),
            ],
          }
        : {}),
    },
    orderBy: [{ name: 'asc' }],
  });

  const lowStock = parts.filter((part) => part.quantity <= part.threshold);
  const visible = filter === 'low' ? lowStock : parts;
  const totalValue = parts.reduce((sum, part) => sum + part.quantity * part.unitPrice, 0);

  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-3 gap-2">
        <Stat label="部品種類" value={`${parts.length}`} />
        <Stat label="要発注" value={`${lowStock.length}`} accent={lowStock.length > 0} />
        <Stat label="在庫金額" value={formatYen(totalValue)} />
      </div>

      <SearchForm defaultValue={keyword} />

      <div className="flex gap-2 text-sm">
        <FilterTab href={`/?q=${encodeURIComponent(keyword)}`} active={filter !== 'low'}>
          すべて
        </FilterTab>
        <FilterTab href={`/?q=${encodeURIComponent(keyword)}&filter=low`} active={filter === 'low'}>
          要発注のみ
        </FilterTab>
      </div>

      {visible.length === 0 ? (
        <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
          該当する部品がありません。
          <br />
          <Link href="/parts/new" className="mt-2 inline-block font-semibold text-slate-900 underline">
            部品を追加する
          </Link>
          <span className="mx-2 text-slate-300">/</span>
          <Link href="/parts/import" className="inline-block font-semibold text-slate-900 underline">
            Excel から一括登録
          </Link>
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {visible.map((part) => {
            const isLow = part.quantity <= part.threshold;
            return (
              <li key={part.id}>
                <Link
                  href={`/parts/${part.id}`}
                  className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm active:bg-slate-50"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold text-slate-900">{part.name}</p>
                    <p className="truncate text-xs text-slate-500">
                      {part.partNumber}
                      {part.location && ` ・ ${part.location}`}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {formatYen(part.unitPrice)} / {part.unit}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p
                      className={`text-2xl leading-none font-bold tabular-nums ${isLow ? 'text-red-600' : 'text-slate-900'}`}
                    >
                      {part.quantity}
                    </p>
                    <p className="text-xs text-slate-500">{part.unit}</p>
                    {isLow && (
                      <span className="mt-1 inline-block rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-semibold text-red-700">
                        要発注
                      </span>
                    )}
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: string;
  accent?: boolean;
}): React.ReactElement {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3 text-center shadow-sm">
      <p className="text-xs text-slate-500">{label}</p>
      <p className={`truncate text-lg font-bold ${accent ? 'text-red-600' : 'text-slate-900'}`}>{value}</p>
    </div>
  );
}

function FilterTab({
  href,
  active,
  children,
}: {
  href: string;
  active: boolean;
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <Link
      href={href}
      className={`rounded-full px-3 py-1.5 ${active ? 'bg-slate-900 text-white' : 'border border-slate-300 bg-white text-slate-600'}`}
    >
      {children}
    </Link>
  );
}
