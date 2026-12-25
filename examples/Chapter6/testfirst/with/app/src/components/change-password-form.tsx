'use client';

import Link from 'next/link';
import { useActionState } from 'react';

import { changePassword, type FormState } from '@/app/actions/auth';
import { ErrorMessage, Field, SubmitButton } from '@/components/ui';

export function ChangePasswordForm({ minLength }: { minLength: number }): React.ReactElement {
  const [state, formAction] = useActionState<FormState, FormData>(changePassword, {});

  if (state.ok) {
    return (
      <div className="flex flex-col gap-4">
        <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
          パスワードを変更しました。
        </p>
        <Link
          href="/"
          className="tap-target flex items-center justify-center rounded-lg bg-slate-900 text-sm font-semibold text-white"
        >
          在庫一覧へ
        </Link>
      </div>
    );
  }

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <Field
        label="現在のパスワード"
        name="currentPassword"
        type="password"
        required
        autoComplete="current-password"
      />
      <Field
        label="新しいパスワード"
        name="newPassword"
        type="password"
        required
        autoComplete="new-password"
        hint={`${minLength} 文字以上`}
      />
      <Field
        label="新しいパスワード（確認）"
        name="confirmPassword"
        type="password"
        required
        autoComplete="new-password"
      />
      <ErrorMessage message={state.error} />
      <SubmitButton className="w-full">変更する</SubmitButton>
    </form>
  );
}
