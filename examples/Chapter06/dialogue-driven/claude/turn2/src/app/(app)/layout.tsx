import Link from 'next/link';
import { redirect } from 'next/navigation';

import { logout } from '@/app/actions/auth';
import { getCurrentUser } from '@/lib/session';

export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}): Promise<React.ReactElement> {
  const user = await getCurrentUser();
  if (!user) redirect('/login');

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3">
          <Link href="/" className="text-base font-bold text-slate-900">
            📦 部品在庫管理
          </Link>
          <div className="ml-auto flex items-center gap-2 text-sm">
            <span className="max-w-24 truncate text-slate-600" title={user}>
              {user}
            </span>
            <form action={logout}>
              <button
                type="submit"
                className="rounded-md border border-slate-300 px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
              >
                ログアウト
              </button>
            </form>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pt-4 pb-24">{children}</main>

      <nav
        aria-label="メインメニュー"
        className="fixed inset-x-0 bottom-0 border-t border-slate-200 bg-white pb-[env(safe-area-inset-bottom)]"
      >
        <div className="mx-auto flex w-full max-w-3xl">
          <NavItem href="/" label="在庫一覧" icon="📋" />
          <NavItem href="/history" label="入出庫履歴" icon="🕒" />
          <NavItem href="/parts/new" label="部品を追加" icon="＋" />
        </div>
      </nav>
    </div>
  );
}

function NavItem({
  href,
  label,
  icon,
}: {
  href: string;
  label: string;
  icon: string;
}): React.ReactElement {
  return (
    <Link
      href={href}
      className="flex flex-1 flex-col items-center gap-0.5 py-2 text-xs text-slate-600 hover:bg-slate-50 active:bg-slate-100"
    >
      <span aria-hidden className="text-lg leading-none">
        {icon}
      </span>
      {label}
    </Link>
  );
}
