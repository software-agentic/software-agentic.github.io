'use client';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';

import { logout } from '@/app/actions/auth';

/** ヘッダー右上のユーザーメニュー（パスワード変更・利用者管理・ログアウト）。 */
export function UserMenu({
  name,
  loginId,
  isAdmin,
}: {
  name: string;
  loginId: string;
  isAdmin: boolean;
}): React.ReactElement {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (event: MouseEvent | TouchEvent): void => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const handleKeyDown = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('touchstart', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('touchstart', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        aria-label="ユーザーメニュー"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
        className="flex max-w-40 items-center gap-1 rounded-lg border border-slate-300 px-2 py-1.5 text-sm text-slate-700"
      >
        <span aria-hidden>👤</span>
        <span className="truncate">{name}</span>
        <span aria-hidden className="text-xs text-slate-400">
          ▾
        </span>
      </button>

      {open && (
        <div
          role="menu"
          aria-label="ユーザーメニュー"
          className="absolute right-0 z-30 mt-1 w-56 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg"
        >
          <div className="border-b border-slate-100 px-3 py-2">
            <p className="truncate text-sm font-semibold text-slate-900">{name}</p>
            <p className="truncate text-xs text-slate-500">
              {loginId}
              {isAdmin && (
                <span className="ml-1 rounded bg-slate-900 px-1 py-0.5 text-[10px] font-semibold text-white">
                  管理者
                </span>
              )}
            </p>
          </div>

          {isAdmin && (
            <Link
              href="/users"
              role="menuitem"
              onClick={() => setOpen(false)}
              className="tap-target flex items-center px-3 text-sm text-slate-700 hover:bg-slate-50"
            >
              利用者を管理
            </Link>
          )}
          <Link
            href="/settings/password"
            role="menuitem"
            onClick={() => setOpen(false)}
            className="tap-target flex items-center px-3 text-sm text-slate-700 hover:bg-slate-50"
          >
            パスワードを変更
          </Link>
          <form action={logout}>
            <button
              type="submit"
              role="menuitem"
              className="tap-target w-full px-3 text-left text-sm text-slate-700 hover:bg-slate-50"
            >
              ログアウト
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
