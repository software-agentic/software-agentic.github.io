import Link from 'next/link';

import { ChangePasswordForm } from '@/components/change-password-form';
import { getCurrentUser } from '@/lib/session';
import { PASSWORD_MIN_LENGTH } from '@/lib/password';

export const dynamic = 'force-dynamic';

export default async function PasswordPage(): Promise<React.ReactElement> {
  const user = await getCurrentUser();

  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>
      <h1 className="text-lg font-bold text-slate-900">パスワードを変更</h1>

      {user?.mustChangePassword && (
        <p role="alert" className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          初期パスワードのままです。自分だけが知っているパスワードに変更してください。
        </p>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <ChangePasswordForm minLength={PASSWORD_MIN_LENGTH} />
      </div>
    </div>
  );
}
