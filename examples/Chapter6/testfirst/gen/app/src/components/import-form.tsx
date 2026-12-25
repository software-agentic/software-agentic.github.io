'use client';

import Link from 'next/link';
import { useActionState, useEffect, useRef, useState } from 'react';

import {
  commitImport,
  previewImport,
  type CommitState,
  type PreviewState,
} from '@/app/actions/import';
import { ErrorMessage, SubmitButton } from '@/components/ui';
import type { ImportRow } from '@/lib/import';
import { formatYen } from '@/lib/format';

/** 「やり直す」で入力状態を完全に捨てられるよう、内側のフォームを作り直す。 */
export function ImportForm(): React.ReactElement {
  const [attempt, setAttempt] = useState(0);
  return <ImportFormBody key={attempt} onReset={() => setAttempt((count) => count + 1)} />;
}

function ImportFormBody({ onReset }: { onReset: () => void }): React.ReactElement {
  const [fileName, setFileName] = useState('');
  const [previewState, previewAction] = useActionState<PreviewState, FormData>(previewImport, {});
  const [commitState, commitAction] = useActionState<CommitState, FormData>(commitImport, {});
  const anchorRef = useRef<HTMLDivElement>(null);

  // 確認画面・完了画面に切り替わったら、その先頭までスクロールする
  useEffect(() => {
    if (previewState.preview || commitState.result) {
      anchorRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [previewState.preview, commitState.result]);

  if (commitState.result) {
    return (
      <div ref={anchorRef} className="flex flex-col gap-4">
        <div role="status" className="rounded-xl bg-emerald-50 p-4 text-sm text-emerald-800">
          <p className="font-bold">取り込みが完了しました。</p>
          <p className="mt-1">
            新規登録 {commitState.result.created} 件 / 情報更新 {commitState.result.updated} 件
          </p>
        </div>
        <Link
          href="/"
          className="tap-target flex items-center justify-center rounded-lg bg-slate-900 text-sm font-semibold text-white"
        >
          在庫一覧を見る
        </Link>
        <button
          type="button"
          onClick={onReset}
          className="tap-target rounded-lg border border-slate-300 text-sm font-semibold text-slate-700"
        >
          続けて別のファイルを取り込む
        </button>
      </div>
    );
  }

  const preview = previewState.preview;

  // 確認画面
  if (preview) {
    const total = preview.creates.length + preview.updates.length;
    return (
      <form action={commitAction} className="flex flex-col gap-4">
        <div ref={anchorRef} />
        <input type="hidden" name="rows" value={JSON.stringify([...preview.creates, ...preview.updates])} />

        <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm shadow-sm">
          <p className="font-bold text-slate-900">取り込み内容の確認</p>
          <ul className="mt-2 space-y-1 text-slate-700">
            <li>新規登録：{preview.creates.length} 件</li>
            <li>情報更新（型番が既にある部品）：{preview.updates.length} 件</li>
            {preview.errors.length > 0 && (
              <li className="text-red-600">取り込めない行：{preview.errors.length} 件</li>
            )}
          </ul>
          <p className="mt-2 text-xs text-slate-500">
            既にある部品は型番・部品名・単価などの情報だけ更新し、在庫数は変更しません。
          </p>
        </div>

        {preview.errors.length > 0 && (
          <details className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm">
            <summary className="cursor-pointer font-semibold text-red-700">
              取り込めない行を確認する（{preview.errors.length} 件）
            </summary>
            <ul className="mt-2 space-y-1 text-red-700">
              {preview.errors.slice(0, 50).map((error) => (
                <li key={error.rowNumber}>
                  {error.rowNumber} 行目：{error.message}
                </li>
              ))}
              {preview.errors.length > 50 && <li>ほか {preview.errors.length - 50} 件</li>}
            </ul>
          </details>
        )}

        {total > 0 && (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500">
                <tr>
                  <th className="px-3 py-2 font-medium">区分</th>
                  <th className="px-3 py-2 font-medium">型番</th>
                  <th className="px-3 py-2 font-medium">部品名</th>
                  <th className="px-3 py-2 text-right font-medium">単価</th>
                  <th className="px-3 py-2 text-right font-medium">在庫数</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {[
                  ...preview.creates.map((row) => ({ row, isNew: true })),
                  ...preview.updates.map((row) => ({ row, isNew: false })),
                ]
                  .slice(0, 100)
                  .map(({ row, isNew }: { row: ImportRow; isNew: boolean }) => (
                    <tr key={row.partNumber}>
                      <td className="px-3 py-2">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[11px] font-semibold ${isNew ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-700'}`}
                        >
                          {isNew ? '新規' : '更新'}
                        </span>
                      </td>
                      <td className="px-3 py-2 whitespace-nowrap">{row.partNumber}</td>
                      <td className="px-3 py-2">{row.name}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{formatYen(row.unitPrice)}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{isNew ? row.quantity : '—'}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            {total > 100 && (
              <p className="border-t border-slate-100 px-3 py-2 text-xs text-slate-500">
                ほか {total - 100} 件（すべて取り込まれます）
              </p>
            )}
          </div>
        )}

        <ErrorMessage message={commitState.error} />

        <div className="flex gap-2">
          <button
            type="button"
            onClick={onReset}
            className="tap-target flex-1 rounded-lg border border-slate-300 text-sm font-semibold text-slate-700"
          >
            やり直す
          </button>
          {total > 0 && <SubmitButton className="flex-1">{total} 件を登録する</SubmitButton>}
        </div>
      </form>
    );
  }

  // ファイル選択画面
  return (
    <form action={previewAction} className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <label htmlFor="file" className="text-sm font-medium text-slate-700">
          Excel（.xlsx）または CSV ファイル
        </label>
        <input
          id="file"
          name="file"
          type="file"
          required
          accept=".xlsx,.xlsm,.csv,.txt,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
          onChange={(event) => setFileName(event.target.files?.[0]?.name ?? '')}
          className="rounded-lg border border-slate-300 bg-white p-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-900 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-white"
        />
        {fileName && <p className="text-xs text-slate-500">選択中: {fileName}</p>}
      </div>

      <ErrorMessage message={previewState.error} />
      <SubmitButton className="w-full">内容を確認する</SubmitButton>
    </form>
  );
}
