import { LoginForm } from './login-form';

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}): Promise<React.ReactElement> {
  const { next } = await searchParams;

  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-xl font-bold text-slate-900">📦 部品在庫管理</h1>
        <p className="mt-1 mb-6 text-sm text-slate-600">
          名前と部署の合言葉を入力してください。名前は入出庫の記録者として残ります。
        </p>
        <LoginForm next={next} />
      </div>
    </div>
  );
}
