'use client';

import { useActionState, useEffect, useRef, useState } from 'react';

import { moveStock, type FormState } from '@/app/actions/parts';
import { ErrorMessage, SubmitButton } from '@/components/ui';

type MoveType = 'IN' | 'OUT' | 'ADJUST';

const TABS: { type: MoveType; label: string; activeClass: string }[] = [
  { type: 'IN', label: '入庫', activeClass: 'bg-emerald-600 text-white' },
  { type: 'OUT', label: '出庫', activeClass: 'bg-orange-600 text-white' },
  { type: 'ADJUST', label: '棚卸', activeClass: 'bg-slate-700 text-white' },
];

export function StockForm({
  partId,
  unit,
  unitPrice,
  quantity,
}: {
  partId: string;
  unit: string;
  unitPrice: number;
  quantity: number;
}): React.ReactElement {
  const [type, setType] = useState<MoveType>('IN');
  const [state, formAction] = useActionState<FormState, FormData>(moveStock.bind(null, partId), {});
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (state.ok) formRef.current?.reset();
  }, [state]);

  return (
    <form ref={formRef} action={formAction} className="flex flex-col gap-3">
      <div className="grid grid-cols-3 gap-1 rounded-xl bg-slate-100 p-1" role="group" aria-label="操作の種別">
        {TABS.map((tab) => (
          <button
            key={tab.type}
            type="button"
            aria-pressed={type === tab.type}
            onClick={() => setType(tab.type)}
            className={`tap-target rounded-lg text-sm font-semibold ${type === tab.type ? tab.activeClass : 'text-slate-600'}`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <input type="hidden" name="type" value={type} />

      <div className="flex flex-col gap-1">
        <label htmlFor="quantity" className="text-sm font-medium text-slate-700">
          {type === 'ADJUST' ? `実際に数えた在庫数（${unit}）` : `数量（${unit}）`}
        </label>
        <QuantityInput key={type} initial={type === 'ADJUST' ? quantity : 1} />
      </div>

      {type === 'IN' && (
        <div className="flex flex-col gap-1">
          <label htmlFor="unitPrice" className="text-sm font-medium text-slate-700">
            単価（円）
          </label>
          <input
            id="unitPrice"
            name="unitPrice"
            type="number"
            min={0}
            step={1}
            inputMode="numeric"
            defaultValue={unitPrice}
            className="tap-target rounded-lg border border-slate-300 bg-white px-3 text-base"
          />
          <p className="text-xs text-slate-500">変更すると部品マスタの単価も更新されます。</p>
        </div>
      )}

      <div className="flex flex-col gap-1">
        <label htmlFor="note" className="text-sm font-medium text-slate-700">
          メモ（任意）
        </label>
        <input
          id="note"
          name="note"
          type="text"
          placeholder={type === 'OUT' ? '使用した案件名など' : '発注先・ロット番号など'}
          className="tap-target rounded-lg border border-slate-300 bg-white px-3 text-base"
        />
      </div>

      <ErrorMessage message={state.error} />
      {state.ok && (
        <p role="status" className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
          登録しました。
        </p>
      )}
      <SubmitButton className="w-full">記録する</SubmitButton>
    </form>
  );
}

/** スマホで打ちやすいよう ± ボタンを備えた数量入力。 */
function QuantityInput({ initial }: { initial: number }): React.ReactElement {
  const [value, setValue] = useState(initial);

  return (
    <div className="flex items-stretch gap-2">
      <button
        type="button"
        aria-label="1 減らす"
        onClick={() => setValue((current) => Math.max(0, current - 1))}
        className="tap-target w-14 rounded-lg border border-slate-300 bg-white text-xl font-bold text-slate-700"
      >
        −
      </button>
      <input
        id="quantity"
        name="quantity"
        type="number"
        min={0}
        step={1}
        inputMode="numeric"
        required
        value={value}
        onChange={(event) => setValue(Number(event.target.value))}
        className="tap-target min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 text-center text-xl font-bold tabular-nums"
      />
      <button
        type="button"
        aria-label="1 増やす"
        onClick={() => setValue((current) => current + 1)}
        className="tap-target w-14 rounded-lg border border-slate-300 bg-white text-xl font-bold text-slate-700"
      >
        ＋
      </button>
    </div>
  );
}
