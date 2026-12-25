import Link from 'next/link';

import { PartForm } from '@/components/part-form';

export default function NewPartPage(): React.ReactElement {
  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>
      <h1 className="text-lg font-bold text-slate-900">部品を追加</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <PartForm />
      </div>
    </div>
  );
}
