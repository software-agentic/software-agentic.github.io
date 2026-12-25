'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';

/** 型番・部品名などのインクリメンタル検索。入力停止 300ms 後に URL を更新する。 */
export function SearchForm({ defaultValue }: { defaultValue: string }): React.ReactElement {
  const router = useRouter();
  const [value, setValue] = useState(defaultValue);
  const timerRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  // アンマウント時に予約済みの遷移を取り消す
  useEffect(() => () => clearTimeout(timerRef.current), []);

  const handleChange = (next: string): void => {
    setValue(next);
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      const query = next.trim();
      router.replace(query ? `/?q=${encodeURIComponent(query)}` : '/', { scroll: false });
    }, 300);
  };

  return (
    <input
      type="search"
      value={value}
      onChange={(event) => handleChange(event.target.value)}
      placeholder="型番・部品名・保管場所で検索"
      aria-label="部品を検索"
      className="tap-target w-full rounded-xl border border-slate-300 bg-white px-3 text-base outline-none focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10"
    />
  );
}
