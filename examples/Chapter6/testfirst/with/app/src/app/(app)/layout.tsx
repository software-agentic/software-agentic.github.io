import Link from 'next/link';
import { redirect } from 'next/navigation';

import { UserMenu } from '@/components/user-menu';
import { ensureNormalizedLocations } from '@/lib/bootstrap';
import { getCurrentUser } from '@/lib/session';

export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}): Promise<React.ReactElement> {
  const user = await getCurrentUser();
  if (!user) redirect('/login');

  // 表記統一を導入する前に登録された保管場所を、起動後の初回アクセス時に揃える
  await ensureNormalizedLocations();

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3">
          <Link href="/" className="text-base font-bold text-slate-900">
            📦 部品在庫管理
          </Link>
          <div className="ml-auto">
            <UserMenu name={user.name} loginId={user.loginId} isAdmin={user.role === 'ADMIN'} />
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
