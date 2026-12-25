import Link from 'next/link';

import { ImportForm } from '@/components/import-form';

export default function ImportPage(): React.ReactElement {
  return (
    <div className="flex flex-col gap-4">
      <Link href="/" className="text-sm text-slate-500">
        ← 在庫一覧
      </Link>
      <h1 className="text-lg font-bold text-slate-900">Excel / CSV から一括登録</h1>

      <details className="rounded-xl border border-slate-200 bg-white p-4 text-sm shadow-sm" open>
        <summary className="cursor-pointer font-bold text-slate-900">ファイルの作り方</summary>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-slate-700">
          <li>1 行目を見出しにして、2 行目以降に部品を 1 行ずつ書きます。</li>
          <li>
            <strong>型番</strong>と<strong>部品名</strong>は必須です。ほかの列は無くても構いません。
          </li>
          <li>Excel なら「.xlsx」のまま、または「CSV」で保存してアップロードしてください。</li>
        </ol>

        <p className="mt-3 text-slate-700">使える見出し（別名も自動で認識します）</p>
        <div className="mt-1 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <tbody className="divide-y divide-slate-100">
              {[
                ['型番（必須）', '品番 / part number'],
                ['部品名（必須）', '名称 / 品名 / name'],
                ['カテゴリ', '分類 / category'],
                ['メーカー', '製造元 / maker'],
                ['単価', '「1,200」「¥1200」なども可'],
                ['単位', '既定は「個」'],
                ['在庫数', '初期在庫 / 数量。新規登録のときだけ反映'],
                ['発注点', '最低在庫 / 安全在庫'],
                ['保管場所', '棚番 / 置き場。「A-1 棚」の形に自動で揃います'],
                ['備考', 'メモ'],
              ].map(([column, alias]) => (
                <tr key={column}>
                  <th scope="row" className="py-1 pr-3 font-medium whitespace-nowrap text-slate-800">
                    {column}
                  </th>
                  <td className="py-1 text-slate-500">{alias}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <a
          href="/api/import-template.csv"
          className="tap-target mt-3 flex items-center justify-center rounded-lg border border-slate-300 text-sm font-semibold text-slate-700"
        >
          テンプレート CSV をダウンロード
        </a>
      </details>

      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <ImportForm />
      </section>

      <p className="text-xs text-slate-500">
        既に登録されている型番は、部品情報だけ更新され在庫数は変わりません（在庫は入庫・出庫・棚卸の記録でのみ変化します）。
      </p>
    </div>
  );
}
