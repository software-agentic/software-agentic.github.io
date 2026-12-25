import Link from 'next/link';
import { notFound } from 'next/navigation';

import { PartForm } from '@/components/part-form';
import { prisma } from '@/lib/db';

export const dynamic = 'force-dynamic';

export default async function EditPartPage({
  params,
}: {
  params: Promise<{ id: string }>;
}): Promise<React.ReactElement> {
  const { id } = await params;
  const part = await prisma.part.findUnique({ where: { id } });
  if (!part) notFound();

  return (
    <div className="flex flex-col gap-4">
      <Link href={`/parts/${part.id}`} className="text-sm text-slate-500">
        ← 部品詳細
      </Link>
      <h1 className="text-lg font-bold text-slate-900">部品情報を編集</h1>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <PartForm part={part} />
      </div>
      <p className="text-xs text-slate-500">
        在庫数はここでは変更できません。数え直した結果を反映するときは、部品詳細の「棚卸」から記録してください。
      </p>
    </div>
  );
}
