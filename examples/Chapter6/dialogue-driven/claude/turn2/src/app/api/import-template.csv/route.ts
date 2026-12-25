import { NextResponse } from 'next/server';

import { templateCsv } from '@/lib/import';
import { getCurrentUser } from '@/lib/session';

export const dynamic = 'force-dynamic';

/** 一括登録用のテンプレート CSV を配布する。 */
export async function GET(): Promise<NextResponse> {
  const user = await getCurrentUser();
  if (!user) return new NextResponse('Unauthorized', { status: 401 });

  return new NextResponse(templateCsv(), {
    headers: {
      'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': 'attachment; filename="parts-template.csv"',
      'Cache-Control': 'no-store',
    },
  });
}
