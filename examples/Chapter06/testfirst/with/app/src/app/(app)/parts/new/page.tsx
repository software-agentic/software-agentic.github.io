import Link from 'next/link';

import { PartForm } from '@/components/part-form';

export default function NewPartPage(): React.ReactElement {
  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>
      <h1 className="text-lg font-bold text-slate-900">部品を追加</h1>

      <Link
        href="/parts/import"
        className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm active:bg-slate-50"
      >
        <span aria-hidden className="text-xl">
          📄
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold text-slate-900">Excel / CSV から一括登録</span>
          <span className="block text-xs text-slate-500">手元の部品リストをまとめて取り込みます</span>
        </span>
        <span aria-hidden className="text-slate-400">
          →
        </span>
      </Link>

      <h2 className="text-sm font-bold text-slate-700">1 件ずつ入力する</h2>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <PartForm />
      </div>
    </div>
  );
}
