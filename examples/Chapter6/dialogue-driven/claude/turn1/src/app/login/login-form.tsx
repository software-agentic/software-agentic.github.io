'use client';

import { useActionState } from 'react';

import { login, type FormState } from '@/app/actions/auth';
import { ErrorMessage, Field, SubmitButton } from '@/components/ui';

export function LoginForm({ next }: { next?: string }): React.ReactElement {
  const [state, formAction] = useActionState<FormState, FormData>(login, {});

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <input type="hidden" name="next" value={next ?? ''} />
      <Field label="名前" name="userName" required placeholder="山田 太郎" />
      <Field label="合言葉" name="password" type="password" required />
      <ErrorMessage message={state.error} />
      <SubmitButton className="w-full">ログイン</SubmitButton>
    </form>
  );
}
