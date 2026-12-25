'use server';

import { redirect } from 'next/navigation';
import { z } from 'zod';

import { createSession, destroySession, verifyPassword } from '@/lib/session';

export type FormState = { error?: string };

const loginSchema = z.object({
  userName: z.string().trim().min(1, '名前を入力してください').max(30, '名前は 30 文字までです'),
  password: z.string().min(1, '合言葉を入力してください'),
  next: z.string().optional(),
});

export async function login(_prev: FormState, formData: FormData): Promise<FormState> {
  const parsed = loginSchema.safeParse({
    userName: formData.get('userName'),
    password: formData.get('password'),
    next: formData.get('next'),
  });
  if (!parsed.success) {
    return { error: parsed.error.issues[0]?.message ?? '入力内容を確認してください' };
  }
  if (!verifyPassword(parsed.data.password)) {
    return { error: '合言葉が違います' };
  }

  await createSession(parsed.data.userName);
  // オープンリダイレクト防止のため、自サイト内の相対パスのみ許可する
  const next = parsed.data.next;
  redirect(next && next.startsWith('/') && !next.startsWith('//') ? next : '/');
}

export async function logout(): Promise<void> {
  await destroySession();
  redirect('/login');
}
