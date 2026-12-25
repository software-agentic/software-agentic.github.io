import { readSheet } from "read-excel-file/node";

export type ImportPart = {
  rowNumber: number;
  modelNumber: string;
  name: string;
  category: string;
  location: string;
  unitPrice: number;
  reorderPoint: number;
  note: string;
  status: "new" | "existing" | "error";
  errors: string[];
};

const aliases: Record<Exclude<keyof ImportPart, "rowNumber" | "status" | "errors">, string[]> = {
  modelNumber: ["型番", "品番", "modelnumber", "model_number", "sku"],
  name: ["部品名", "名称", "name"],
  category: ["カテゴリ", "分類", "category"],
  location: ["保管場所", "棚番", "location"],
  unitPrice: ["単価", "単価（円）", "価格", "unitprice", "unit_price"],
  reorderPoint: ["発注点", "最小在庫", "reorderpoint", "reorder_point"],
  note: ["備考", "メモ", "note"],
};

const normalizeHeader = (value: unknown) => String(value ?? "").trim().toLowerCase().replace(/[\s_-]/g, "");
const cellText = (value: unknown, max: number) => String(value ?? "").trim().slice(0, max);
const nonNegativeInteger = (value: unknown) => {
  if (value === null || value === "") return 0;
  const parsed = typeof value === "number" ? value : Number(String(value).replace(/[,￥¥円\s]/g, ""));
  return Number.isInteger(parsed) && parsed >= 0 ? parsed : NaN;
};

export async function parsePartsWorkbook(buffer: Buffer): Promise<ImportPart[]> {
  const rows = await readSheet(buffer, 1);
  if (rows.length === 0) throw new Error("Excelにデータがありません。");
  if (rows.length > 501) throw new Error("一度に登録できるのは500件までです。");
  const headers = rows[0].map(normalizeHeader);
  const indexes = Object.fromEntries(Object.entries(aliases).map(([key, names]) => [
    key,
    headers.findIndex(header => names.map(normalizeHeader).includes(header)),
  ])) as Record<keyof typeof aliases, number>;
  if (indexes.modelNumber < 0 || indexes.name < 0) {
    throw new Error("1行目に「型番」と「部品名」の列が必要です。");
  }

  const seen = new Set<string>();
  return rows.slice(1).filter(row => row.some(cell => cell !== null && String(cell).trim() !== "")).map((row, offset) => {
    const value = (key: keyof typeof aliases) => indexes[key] < 0 ? null : row[indexes[key]];
    const modelNumber = cellText(value("modelNumber"), 100);
    const name = cellText(value("name"), 200);
    const unitPrice = nonNegativeInteger(value("unitPrice"));
    const reorderPoint = nonNegativeInteger(value("reorderPoint"));
    const errors: string[] = [];
    if (!modelNumber) errors.push("型番が未入力です");
    if (!name) errors.push("部品名が未入力です");
    if (Number.isNaN(unitPrice)) errors.push("単価は0以上の整数で入力してください");
    if (Number.isNaN(reorderPoint)) errors.push("発注点は0以上の整数で入力してください");
    const normalizedModel = modelNumber.toLowerCase();
    if (normalizedModel && seen.has(normalizedModel)) errors.push("ファイル内で型番が重複しています");
    seen.add(normalizedModel);
    return {
      rowNumber: offset + 2,
      modelNumber,
      name,
      category: cellText(value("category"), 100),
      location: cellText(value("location"), 100),
      unitPrice: Number.isNaN(unitPrice) ? 0 : unitPrice,
      reorderPoint: Number.isNaN(reorderPoint) ? 0 : reorderPoint,
      note: cellText(value("note"), 1000),
      status: errors.length ? "error" : "new",
      errors,
    };
  });
}
