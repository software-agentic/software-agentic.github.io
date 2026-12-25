'use client';

import { useActionState } from 'react';

import { createPart, updatePart, type FormState } from '@/app/actions/parts';
import { ErrorMessage, Field, SubmitButton } from '@/components/ui';

export type PartFormValues = {
  id: string;
  partNumber: string;
  name: string;
  category: string;
  maker: string;
  unit: string;
  unitPrice: number;
  threshold: number;
  location: string;
  note: string;
};

/** 「a-1棚」などと入力しても保存時に統一されることを伝える補足。 */
const LOCATION_HINT = '「A-1 棚」の形に自動で揃います';

export function PartForm({ part }: { part?: PartFormValues }): React.ReactElement {
  const action = part ? updatePart.bind(null, part.id) : createPart;
  const [state, formAction] = useActionState<FormState, FormData>(action, {});

  return (
    <form action={formAction} className="flex flex-col gap-4">
      <Field label="型番" name="partNumber" required defaultValue={part?.partNumber} placeholder="RC0603FR-0710KL" />
      <Field label="部品名" name="name" required defaultValue={part?.name} placeholder="チップ抵抗 10kΩ" />
      <div className="grid grid-cols-2 gap-3">
        <Field label="カテゴリ" name="category" defaultValue={part?.category} placeholder="抵抗" />
        <Field label="メーカー" name="maker" defaultValue={part?.maker} placeholder="YAGEO" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field
          label="単価（円）"
          name="unitPrice"
          type="number"
          min={0}
          inputMode="numeric"
          defaultValue={part?.unitPrice ?? 0}
        />
        <Field label="単位" name="unit" defaultValue={part?.unit ?? '個'} placeholder="個" />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Field
          label="発注点"
          name="threshold"
          type="number"
          min={0}
          inputMode="numeric"
          defaultValue={part?.threshold ?? 0}
          hint="この数量以下で警告"
        />
        {part ? (
          <Field label="保管場所" name="location" defaultValue={part.location} placeholder="A-3 棚" hint={LOCATION_HINT} />
        ) : (
          <Field label="初期在庫" name="quantity" type="number" min={0} inputMode="numeric" defaultValue={0} />
        )}
      </div>
      {!part && <Field label="保管場所" name="location" placeholder="A-3 棚" hint={LOCATION_HINT} />}

      <div className="flex flex-col gap-1">
        <label htmlFor="field-note" className="text-sm font-medium text-slate-700">
          備考
        </label>
        <textarea
          id="field-note"
          name="note"
          rows={3}
          defaultValue={part?.note}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-base"
        />
      </div>

      <ErrorMessage message={state.error} />
      <SubmitButton className="w-full">{part ? '保存する' : '登録する'}</SubmitButton>
    </form>
  );
}
