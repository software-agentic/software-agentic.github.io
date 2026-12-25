import { redirect } from 'next/navigation';

import { INITIAL_ADMIN_LOGIN_ID, ensureInitialAdmin } from '@/lib/bootstrap';
import { getCurrentUser } from '@/lib/session';

import { LoginForm } from './login-form';

export const dynamic = 'force-dynamic';

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}): Promise<React.ReactElement> {
  // 既にログイン済みなら在庫一覧へ（無効な Cookie の場合はそのままログイン画面を出す）
  if (await getCurrentUser()) redirect('/');

  const { next } = await searchParams;
  // 利用者が 1 人もいなければ初期管理者を用意し、その旨を画面に出す
  const createdInitialAdmin = await ensureInitialAdmin();

  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-bold text-slate-900">📦 部品在庫管理</h1>
        <p className="mt-1 mb-6 text-sm text-slate-600">
          ログイン ID とパスワードを入力してください。入出庫の記録者にはログイン中の名前が自動で入ります。
        </p>

        {createdInitialAdmin && (
          <div className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
            <p className="font-semibold">初期管理者アカウントを作成しました。</p>
            <p className="mt-1">
              ログイン ID: <code className="font-mono">{INITIAL_ADMIN_LOGIN_ID}</code>
              <br />
              パスワードは環境変数 <code className="font-mono">INITIAL_ADMIN_PASSWORD</code> の値です。
              最初のログイン後にパスワードを変更してください。
            </p>
          </div>
        )}

        <LoginForm next={next} />
      </div>
    </div>
  );
}
