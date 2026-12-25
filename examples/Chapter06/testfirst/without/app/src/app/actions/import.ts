'use server';

import { revalidatePath } from 'next/cache';
import { z } from 'zod';

import { prisma } from '@/lib/db';
import { readTable, validateTable, type ImportError, type ImportRow } from '@/lib/import';
import { LOCATION_MAX_LENGTH, normalizeLocation } from '@/lib/location';
import { requireUser } from '@/lib/session';

const MAX_FILE_BYTES = 5 * 1024 * 1024; // 5MB
const MAX_ROWS = 2000;

export type PreviewState = {
  error?: string;
  preview?: {
    /** 新規登録される行 */
    creates: ImportRow[];
    /** 既存の型番と一致し、部品情報が更新される行 */
    updates: ImportRow[];
    /** 取り込めなかった行 */
    errors: ImportError[];
  };
};

export type CommitState = {
  error?: string;
  result?: { created: number; updated: number };
};

/** アップロードされたファイルを解析し、登録内容を確認用に返す（DB は変更しない）。 */
export async function previewImport(_prev: PreviewState, formData: FormData): Promise<PreviewState> {
  await requireUser();

  const file = formData.get('file');
  if (!(file instanceof File) || file.size === 0) return { error: 'ファイルを選んでください' };
  if (file.size > MAX_FILE_BYTES) return { error: 'ファイルが大きすぎます（5MB まで）' };

  let rows: ImportRow[];
  let errors: ImportError[];
  try {
    const table = await readTable(file.name, await file.arrayBuffer());
    ({ rows, errors } = validateTable(table));
  } catch (error) {
    return { error: error instanceof Error ? error.message : 'ファイルを読み取れませんでした' };
  }

  if (rows.length > MAX_ROWS) {
    return { error: `一度に取り込めるのは ${MAX_ROWS} 行までです（${rows.length} 行ありました）` };
  }

  const existing = await prisma.part.findMany({
    where: { partNumber: { in: rows.map((row) => row.partNumber) } },
    select: { partNumber: true },
  });
  const existingNumbers = new Set(existing.map((part) => part.partNumber));

  return {
    preview: {
      creates: rows.filter((row) => !existingNumbers.has(row.partNumber)),
      updates: rows.filter((row) => existingNumbers.has(row.partNumber)),
      errors,
    },
  };
}

const rowSchema = z.object({
  rowNumber: z.number().int(),
  partNumber: z.string().trim().min(1).max(60),
  name: z.string().trim().min(1).max(80),
  category: z.string().max(40),
  maker: z.string().max(40),
  unitPrice: z.number().int().min(0),
  unit: z.string().max(10),
  threshold: z.number().int().min(0),
  // 確認画面から戻ってきた値も、念のためもう一度表記を統一してから保存する
  location: z.string().max(LOCATION_MAX_LENGTH).transform(normalizeLocation),
  note: z.string().max(500),
  quantity: z.number().int().min(0),
});

/**
 * 確認画面で承認された内容を実際に登録する。
 * 既存の型番は部品情報のみ更新し、在庫数は動かさない（在庫は入出庫の記録でのみ変える）。
 */
export async function commitImport(_prev: CommitState, formData: FormData): Promise<CommitState> {
  const user = await requireUser();

  const parsed = z
    .array(rowSchema)
    .max(MAX_ROWS)
    .safeParse(JSON.parse(String(formData.get('rows') ?? '[]')));
  if (!parsed.success || parsed.data.length === 0) {
    return { error: '取り込む内容が見つかりません。もう一度ファイルを選んでください' };
  }

  let created = 0;
  let updated = 0;

  try {
    await prisma.$transaction(async (tx) => {
      for (const row of parsed.data) {
        const master = {
          name: row.name,
          category: row.category,
          maker: row.maker,
          unitPrice: row.unitPrice,
          unit: row.unit || '個',
          threshold: row.threshold,
          location: row.location,
          note: row.note,
        };

        const existing = await tx.part.findUnique({ where: { partNumber: row.partNumber } });
        if (existing) {
          // 削除済みの部品が同じ型番で来た場合は復活させる
          await tx.part.update({ where: { id: existing.id }, data: { ...master, archived: false } });
          updated += 1;
          continue;
        }

        const part = await tx.part.create({
          data: { ...master, partNumber: row.partNumber, quantity: row.quantity },
        });
        if (row.quantity > 0) {
          await tx.transaction.create({
            data: {
              partId: part.id,
              type: 'IN',
              quantity: row.quantity,
              unitPrice: part.unitPrice,
              balance: row.quantity,
              userId: user.id,
              userName: user.name,
              note: 'ファイルから一括登録',
            },
          });
        }
        created += 1;
      }
      // 行数が多いと既定の 5 秒では足りないため、余裕を持たせる
    }, { timeout: 120_000, maxWait: 10_000 });
  } catch (error) {
    return { error: error instanceof Error ? `登録に失敗しました: ${error.message}` : '登録に失敗しました' };
  }

  revalidatePath('/');
  revalidatePath('/history');
  return { result: { created, updated } };
}
