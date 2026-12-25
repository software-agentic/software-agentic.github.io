'use client';

import { useActionState } from 'react';

import { login, type FormState } from '@/app/actions/auth';
import { ErrorMessage, Field, SubmitButton } from '@/components/ui';

export function LoginForm({ next }: { next?: string }): React.ReactElement {
  const [state, formAction] = useActionState<FormState, FormData>(login, {});

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <input type="hidden" name="next" value={next ?? ''} />
      <Field label="ログイン ID" name="loginId" required placeholder="yamada" autoComplete="username" />
      <Field
        label="パスワード"
        name="password"
        type="password"
        required
        autoComplete="current-password"
      />
      <ErrorMessage message={state.error} />
      <SubmitButton className="w-full">ログイン</SubmitButton>
    </form>
  );
}
