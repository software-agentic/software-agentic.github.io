import ExcelJS from 'exceljs';

import { normalizeLocation } from '@/lib/location';

/** 取り込み後に部品マスタへ書き込む 1 行分のデータ。 */
export type ImportRow = {
  /** 元ファイルの行番号（見出し行を 1 とする）。エラー表示に使う */
  rowNumber: number;
  partNumber: string;
  name: string;
  category: string;
  maker: string;
  unitPrice: number;
  unit: string;
  threshold: number;
  location: string;
  note: string;
  /** 初期在庫。新規登録のときだけ使う（既存部品の在庫は入出庫でしか動かさない） */
  quantity: number;
};

export type ImportError = { rowNumber: number; message: string };

export type ParseResult = { rows: ImportRow[]; errors: ImportError[] };

/** 見出し行の表記ゆれを吸収するための対応表。 */
const COLUMN_ALIASES: Record<keyof Omit<ImportRow, 'rowNumber'>, string[]> = {
  partNumber: ['型番', '品番', 'partnumber', 'part number', 'part_no', 'partno'],
  name: ['部品名', '名称', '品名', 'name'],
  category: ['カテゴリ', 'カテゴリー', '分類', 'category'],
  maker: ['メーカー', 'メーカ', '製造元', 'maker', 'manufacturer'],
  unitPrice: ['単価', '単価(円)', '単価（円）', 'price', 'unitprice'],
  unit: ['単位', 'unit'],
  threshold: ['発注点', '最低在庫', '安全在庫', 'threshold'],
  location: ['保管場所', '置き場', '棚番', 'location'],
  note: ['備考', 'メモ', 'note', 'remarks'],
  quantity: ['在庫数', '初期在庫', '数量', 'quantity', 'stock'],
};

const REQUIRED_COLUMNS: (keyof typeof COLUMN_ALIASES)[] = ['partNumber', 'name'];

/** 全角英数字・空白・記号を吸収して見出しを突き合わせる。 */
function normalizeHeader(value: string): string {
  return value
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[\s_・\-]/g, '')
    .replace(/[()（）]/g, '')
    .trim();
}

function buildHeaderMap(headers: string[]): {
  map: Partial<Record<keyof typeof COLUMN_ALIASES, number>>;
  missing: string[];
} {
  const map: Partial<Record<keyof typeof COLUMN_ALIASES, number>> = {};
  headers.forEach((header, index) => {
    const normalized = normalizeHeader(header);
    if (!normalized) return;
    for (const [field, aliases] of Object.entries(COLUMN_ALIASES) as [
      keyof typeof COLUMN_ALIASES,
      string[],
    ][]) {
      if (map[field] !== undefined) continue;
      if (aliases.some((alias) => normalizeHeader(alias) === normalized)) map[field] = index;
    }
  });

  const missing = REQUIRED_COLUMNS.filter((field) => map[field] === undefined).map(
    (field) => COLUMN_ALIASES[field][0],
  );
  return { map, missing };
}

/** 「1,200 円」「¥1200」なども数値として読み取る。 */
function toInteger(raw: string): number | null {
  const normalized = raw.normalize('NFKC').replace(/[,¥￥円\s]/g, '');
  if (!normalized) return 0;
  const value = Number(normalized);
  if (!Number.isFinite(value)) return null;
  return Math.round(value);
}

function cellText(value: unknown): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') return value.trim();
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (value instanceof Date) return value.toISOString();
  if (typeof value === 'object') {
    const rich = value as { text?: string; result?: unknown; richText?: { text: string }[] };
    if (typeof rich.text === 'string') return rich.text.trim();
    if (Array.isArray(rich.richText)) return rich.richText.map((part) => part.text).join('').trim();
    if (rich.result !== undefined) return cellText(rich.result);
  }
  return String(value).trim();
}

/** CSV 1 行分を分解する（RFC 4180 のクォート対応）。 */
function splitCsvLine(line: string): string[] {
  const cells: string[] = [];
  let current = '';
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (quoted) {
      if (char === '"') {
        if (line[i + 1] === '"') {
          current += '"';
          i += 1;
        } else quoted = false;
      } else current += char;
    } else if (char === '"') quoted = true;
    else if (char === ',') {
      cells.push(current);
      current = '';
    } else current += char;
  }
  cells.push(current);
  return cells.map((cell) => cell.trim());
}

function parseCsv(text: string): string[][] {
  // 改行を含むセルにも対応するため、1 文字ずつ走査して行に切り分ける
  const lines: string[] = [];
  let current = '';
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (char === '"') quoted = !quoted;
    if (!quoted && (char === '\n' || char === '\r')) {
      if (char === '\r' && text[i + 1] === '\n') i += 1;
      lines.push(current);
      current = '';
      continue;
    }
    current += char;
  }
  if (current) lines.push(current);

  return lines.filter((line) => line.trim() !== '').map(splitCsvLine);
}

/** Excel が既定で書き出す Shift_JIS の CSV も読めるようにデコードする。 */
function decodeText(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  if (bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    return new TextDecoder('utf-8').decode(bytes.subarray(3));
  }
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder('shift_jis').decode(bytes);
  }
}

async function readXlsx(buffer: ArrayBuffer): Promise<string[][]> {
  const workbook = new ExcelJS.Workbook();
  await workbook.xlsx.load(buffer);
  const sheet = workbook.worksheets[0];
  if (!sheet) return [];

  const table: string[][] = [];
  sheet.eachRow({ includeEmpty: false }, (row) => {
    const cells: string[] = [];
    // row.values は 1 始まりの配列
    const values = Array.isArray(row.values) ? row.values : [];
    for (let i = 1; i < values.length; i += 1) cells.push(cellText(values[i]));
    table.push(cells);
  });
  return table;
}

/** アップロードされたファイルを表形式に読み込む。 */
export async function readTable(fileName: string, buffer: ArrayBuffer): Promise<string[][]> {
  const lower = fileName.toLowerCase();
  if (lower.endsWith('.xlsx') || lower.endsWith('.xlsm')) return readXlsx(buffer);
  if (lower.endsWith('.csv') || lower.endsWith('.txt')) return parseCsv(decodeText(buffer));
  throw new Error('対応していない形式です。.xlsx または .csv を選んでください（.xls は .xlsx で保存し直してください）');
}

/** 表形式データを検証し、登録できる行とエラー行に振り分ける。 */
export function validateTable(table: string[][]): ParseResult {
  const headerIndex = table.findIndex((row) => row.some((cell) => cell !== ''));
  if (headerIndex < 0) throw new Error('ファイルにデータがありません');

  const { map, missing } = buildHeaderMap(table[headerIndex]);
  if (missing.length > 0) {
    throw new Error(`見出し行に「${missing.join('」「')}」の列が見つかりません（1 行目を見出しにしてください）`);
  }

  const rows: ImportRow[] = [];
  const errors: ImportError[] = [];
  const seen = new Map<string, number>();

  const pick = (cells: string[], field: keyof typeof COLUMN_ALIASES): string => {
    const index = map[field];
    return index === undefined ? '' : (cells[index] ?? '').trim();
  };

  for (let i = headerIndex + 1; i < table.length; i += 1) {
    const cells = table[i];
    const rowNumber = i + 1;
    if (cells.every((cell) => cell === '')) continue;

    const partNumber = pick(cells, 'partNumber');
    const name = pick(cells, 'name');
    if (!partNumber) {
      errors.push({ rowNumber, message: '型番が空です' });
      continue;
    }
    if (!name) {
      errors.push({ rowNumber, message: `型番「${partNumber}」の部品名が空です` });
      continue;
    }
    if (partNumber.length > 60 || name.length > 80) {
      errors.push({ rowNumber, message: `型番「${partNumber}」の型番または部品名が長すぎます` });
      continue;
    }

    const duplicatedAt = seen.get(partNumber);
    if (duplicatedAt !== undefined) {
      errors.push({ rowNumber, message: `型番「${partNumber}」がファイル内で重複しています（${duplicatedAt} 行目と同じ）` });
      continue;
    }

    const numbers: Record<'unitPrice' | 'threshold' | 'quantity', number> = {
      unitPrice: 0,
      threshold: 0,
      quantity: 0,
    };
    let invalid: string | null = null;
    for (const field of ['unitPrice', 'threshold', 'quantity'] as const) {
      const parsed = toInteger(pick(cells, field));
      if (parsed === null) {
        invalid = `${COLUMN_ALIASES[field][0]}に数値以外の文字が入っています`;
        break;
      }
      if (parsed < 0) {
        invalid = `${COLUMN_ALIASES[field][0]}は 0 以上で入力してください`;
        break;
      }
      numbers[field] = parsed;
    }
    if (invalid) {
      errors.push({ rowNumber, message: `型番「${partNumber}」の${invalid}` });
      continue;
    }

    seen.set(partNumber, rowNumber);
    rows.push({
      rowNumber,
      partNumber,
      name,
      category: pick(cells, 'category').slice(0, 40),
      maker: pick(cells, 'maker').slice(0, 40),
      unit: pick(cells, 'unit').slice(0, 10) || '個',
      // 保管場所は表記ゆれを吸収してから取り込む（normalizeLocation が長さも整える）
      location: normalizeLocation(pick(cells, 'location')),
      note: pick(cells, 'note').slice(0, 500),
      ...numbers,
    });
  }

  if (rows.length === 0 && errors.length === 0) throw new Error('登録できる行がありません');
  return { rows, errors };
}

/** 記入例つきテンプレート CSV（Excel で開けるよう UTF-8 BOM 付き）。 */
export function templateCsv(): string {
  const header = ['型番', '部品名', 'カテゴリ', 'メーカー', '単価', '単位', '在庫数', '発注点', '保管場所', '備考'];
  const samples = [
    ['RC0603FR-0710KL', 'チップ抵抗 10kΩ', '抵抗', 'YAGEO', '3', '個', '500', '100', 'A-1 棚', ''],
    ['XHP-4', 'XH コネクタ ハウジング 4P', 'コネクタ', 'JST', '12', '個', '150', '30', 'B-1 棚', '在庫僅少'],
  ];
  return `﻿${[header, ...samples].map((row) => row.join(',')).join('\r\n')}\r\n`;
}
