'use server';

import { revalidatePath } from 'next/cache';
import { redirect } from 'next/navigation';
import { z } from 'zod';

import { prisma } from '@/lib/db';
import { LOCATION_MAX_LENGTH, normalizeLocation } from '@/lib/location';
import { requireUser } from '@/lib/session';

export type FormState = { error?: string; ok?: boolean };

const intFromForm = (label: string, min: number) =>
  z.coerce.number({ message: `${label}は数値で入力してください` }).int(`${label}は整数で入力してください`).min(min, `${label}は ${min} 以上で入力してください`);

const partSchema = z.object({
  partNumber: z.string().trim().min(1, '型番を入力してください').max(60, '型番は 60 文字までです'),
  name: z.string().trim().min(1, '部品名を入力してください').max(80, '部品名は 80 文字までです'),
  category: z.string().trim().max(40).default(''),
  maker: z.string().trim().max(40).default(''),
  unit: z.string().trim().max(10).default('個'),
  unitPrice: intFromForm('単価', 0),
  threshold: intFromForm('発注点', 0),
  // 同じ棚が別の場所として登録されないよう、保存前に表記を統一する
  location: z
    .string()
    .trim()
    .max(LOCATION_MAX_LENGTH, `保管場所は ${LOCATION_MAX_LENGTH} 文字までです`)
    .default('')
    .transform(normalizeLocation),
  note: z.string().trim().max(500).default(''),
});

function parsePart(formData: FormData) {
  return partSchema.safeParse({
    partNumber: formData.get('partNumber'),
    name: formData.get('name'),
    category: formData.get('category') ?? '',
    maker: formData.get('maker') ?? '',
    unit: formData.get('unit') || '個',
    unitPrice: formData.get('unitPrice') || 0,
    threshold: formData.get('threshold') || 0,
    location: formData.get('location') ?? '',
    note: formData.get('note') ?? '',
  });
}

export async function createPart(_prev: FormState, formData: FormData): Promise<FormState> {
  const user = await requireUser();
  const parsed = parsePart(formData);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };

  const initialQuantity = z.coerce.number().int().min(0).catch(0).parse(formData.get('quantity') || 0);

  const duplicated = await prisma.part.findUnique({ where: { partNumber: parsed.data.partNumber } });
  if (duplicated) return { error: `型番「${parsed.data.partNumber}」は既に登録されています` };

  const part = await prisma.$transaction(async (tx) => {
    const created = await tx.part.create({ data: { ...parsed.data, quantity: initialQuantity } });
    if (initialQuantity > 0) {
      await tx.transaction.create({
        data: {
          partId: created.id,
          type: 'IN',
          quantity: initialQuantity,
          unitPrice: created.unitPrice,
          balance: initialQuantity,
          userId: user.id,
          userName: user.name,
          note: '初期登録',
        },
      });
    }
    return created;
  });

  revalidatePath('/');
  redirect(`/parts/${part.id}`);
}

export async function updatePart(partId: string, _prev: FormState, formData: FormData): Promise<FormState> {
  await requireUser();
  const parsed = parsePart(formData);
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };

  const duplicated = await prisma.part.findUnique({ where: { partNumber: parsed.data.partNumber } });
  if (duplicated && duplicated.id !== partId) {
    return { error: `型番「${parsed.data.partNumber}」は他の部品で使われています` };
  }

  await prisma.part.update({ where: { id: partId }, data: parsed.data });

  revalidatePath('/');
  revalidatePath(`/parts/${partId}`);
  redirect(`/parts/${partId}`);
}

export async function archivePart(partId: string): Promise<void> {
  await requireUser();
  await prisma.part.update({ where: { id: partId }, data: { archived: true } });
  revalidatePath('/');
  redirect('/');
}

const moveSchema = z.object({
  type: z.enum(['IN', 'OUT', 'ADJUST'], { message: '種別が不正です' }),
  quantity: z.coerce.number({ message: '数量は数値で入力してください' }).int('数量は整数で入力してください'),
  unitPrice: z.coerce.number().int().min(0).optional(),
  note: z.string().trim().max(200).default(''),
});

/** 入庫・出庫・棚卸調整を記録し、在庫数を更新する。 */
export async function moveStock(partId: string, _prev: FormState, formData: FormData): Promise<FormState> {
  const user = await requireUser();
  const parsed = moveSchema.safeParse({
    type: formData.get('type'),
    quantity: formData.get('quantity'),
    unitPrice: formData.get('unitPrice') || undefined,
    note: formData.get('note') ?? '',
  });
  if (!parsed.success) return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };

  const { type, quantity, unitPrice, note } = parsed.data;

  try {
    await prisma.$transaction(async (tx) => {
      const part = await tx.part.findUnique({ where: { id: partId } });
      if (!part) throw new Error('部品が見つかりません');

      let delta: number;
      if (type === 'ADJUST') {
        // ADJUST は「棚卸で数えた実数」を受け取り、差分を履歴に残す
        if (quantity < 0) throw new Error('実数は 0 以上で入力してください');
        delta = quantity - part.quantity;
        if (delta === 0) throw new Error('現在の在庫数と同じです');
      } else {
        if (quantity <= 0) throw new Error('数量は 1 以上で入力してください');
        delta = type === 'IN' ? quantity : -quantity;
      }

      const balance = part.quantity + delta;
      if (balance < 0) throw new Error(`在庫が不足しています（現在 ${part.quantity}${part.unit}）`);

      await tx.part.update({
        where: { id: partId },
        data: {
          quantity: balance,
          // 入庫時に単価が指定されたらマスタの単価も最新化する
          ...(type === 'IN' && unitPrice !== undefined ? { unitPrice } : {}),
        },
      });
      await tx.transaction.create({
        data: {
          partId,
          type,
          quantity: type === 'ADJUST' ? delta : quantity,
          unitPrice: type === 'IN' ? (unitPrice ?? part.unitPrice) : part.unitPrice,
          balance,
          userId: user.id,
          userName: user.name,
          note,
        },
      });
    });
  } catch (error) {
    return { error: error instanceof Error ? error.message : '登録に失敗しました' };
  }

  revalidatePath('/');
  revalidatePath('/history');
  revalidatePath(`/parts/${partId}`);
  return { ok: true };
}
