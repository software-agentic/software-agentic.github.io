import { NextResponse, type NextRequest } from 'next/server';

import { prisma } from '@/lib/db';
import { TRANSACTION_LABEL, formatDateTime, signedQuantity } from '@/lib/format';
import { getCurrentUser } from '@/lib/session';

export const dynamic = 'force-dynamic';

function escapeCsv(value: string | number): string {
  const text = String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

/** 入出庫履歴を Excel で開ける CSV（UTF-8 BOM 付き）として出力する。 */
export async function GET(request: NextRequest): Promise<NextResponse> {
  const user = await getCurrentUser();
  if (!user) return new NextResponse('Unauthorized', { status: 401 });

  const partId = request.nextUrl.searchParams.get('partId') ?? '';
  const type = request.nextUrl.searchParams.get('type') ?? '';

  const transactions = await prisma.transaction.findMany({
    where: {
      ...(partId ? { partId } : {}),
      ...(type === 'IN' || type === 'OUT' || type === 'ADJUST' ? { type } : {}),
    },
    include: {
      part: { select: { name: true, partNumber: true, unit: true } },
      user: { select: { loginId: true } },
    },
    orderBy: { createdAt: 'desc' },
    take: 10000,
  });

  const header = ['日時', '種別', '型番', '部品名', '増減', '単位', '操作後在庫', '単価', '金額', '操作者', 'ログイン ID', 'メモ'];
  const rows = transactions.map((transaction) =>
    [
      formatDateTime(transaction.createdAt),
      TRANSACTION_LABEL[transaction.type] ?? transaction.type,
      transaction.part.partNumber,
      transaction.part.name,
      signedQuantity(transaction.type, transaction.quantity),
      transaction.part.unit,
      transaction.balance,
      transaction.unitPrice,
      Math.abs(transaction.quantity) * transaction.unitPrice,
      transaction.userName,
      transaction.user?.loginId ?? '',
      transaction.note,
    ]
      .map(escapeCsv)
      .join(','),
  );

  const csv = `﻿${[header.join(','), ...rows].join('\r\n')}\r\n`;

  return new NextResponse(csv, {
    headers: {
      'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': 'attachment; filename="inventory-history.csv"',
      'Cache-Control': 'no-store',
    },
  });
}
