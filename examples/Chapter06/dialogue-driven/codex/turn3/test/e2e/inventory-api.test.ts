import { afterAll, beforeAll, describe, expect, test } from "vitest";
import { spawn, type ChildProcess } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { strToU8, zipSync } from "fflate";
import { createClient } from "@libsql/client";
import bcrypt from "bcryptjs";

const port = 31_000 + Math.floor(Math.random() * 1_000);
const base = `http://127.0.0.1:${port}`;
let server: ChildProcess;
let tempDirectory: string;
let cookie = "";

async function request(path: string, options: RequestInit = {}) {
  const isForm = options.body instanceof FormData;
  const response = await fetch(`${base}${path}`, {
    ...options,
    headers: { ...(!isForm ? { "Content-Type": "application/json" } : {}), ...(cookie ? { Cookie: cookie } : {}), ...options.headers },
  });
  const setCookie = response.headers.get("set-cookie");
  if (setCookie) cookie = setCookie.split(";")[0];
  return { response, body: await response.json() as Record<string, any> };
}

beforeAll(async () => {
  tempDirectory = await mkdtemp(join(tmpdir(), "parts-ledger-test-"));
  const databasePath = join(tempDirectory, "test.db");
  const legacyDb = createClient({ url: `file:${databasePath}`, timeout: 5_000 });
  await legacyDb.execute(`CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
  )`);
  await legacyDb.execute({
    sql: "INSERT INTO users (username, display_name, password_hash) VALUES (?, ?, ?)",
    args: ["tester", "テスト担当者", await bcrypt.hash("test-password", 4)],
  });
  legacyDb.close();
  server = spawn(process.execPath, ["dist/server.js"], {
    cwd: process.cwd(),
    env: {
      ...process.env,
      PORT: String(port),
      DATABASE_URL: `file:${databasePath}`,
      ADMIN_USERNAME: "tester",
      ADMIN_PASSWORD: "test-password",
      ADMIN_DISPLAY_NAME: "テスト担当者",
      WB_ENV: "test",
    },
    stdio: "pipe",
  });
  for (let attempt = 0; attempt < 50; attempt++) {
    try { if ((await fetch(`${base}/api/health`)).ok) return; } catch { /* 起動待ち */ }
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error("Test server did not start.");
});

afterAll(async () => {
  server?.kill("SIGTERM");
  await new Promise(resolve => server?.once("exit", resolve));
  if (tempDirectory) await rm(tempDirectory, { recursive: true });
});

describe("在庫管理APIフロー", () => {
  test("未ログインでは在庫を取得できない", async () => {
    const { response } = await request("/api/parts");
    expect(response.status).toBe(401);
  });

  test("ログインして部品を登録し、入出庫履歴を残せる", async () => {
    const login = await request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username: "tester", password: "test-password" }),
    });
    expect(login.response.status).toBe(200);
    expect(login.body.user).toMatchObject({ displayName: "テスト担当者", role: "admin" });

    const created = await request("/api/parts", {
      method: "POST",
      body: JSON.stringify({
        modelNumber: "R-100-10K", name: "抵抗 10kΩ", category: "抵抗器",
        location: "棚 A-03", unitPrice: 12, reorderPoint: 20, note: "1/4W",
      }),
    });
    expect(created.response.status).toBe(201);
    const partId = created.body.part.id;

    const stockIn = await request("/api/movements", {
      method: "POST",
      body: JSON.stringify({ partId, type: "IN", quantity: 50, occurredAt: new Date().toISOString(), note: "初回入庫" }),
    });
    expect(stockIn.body.movement.stockAfter).toBe(50);

    const stockOut = await request("/api/movements", {
      method: "POST",
      body: JSON.stringify({ partId, type: "OUT", quantity: 8, occurredAt: new Date().toISOString(), note: "試作1号" }),
    });
    expect(stockOut.body.movement.stockAfter).toBe(42);

    const parts = await request("/api/parts?q=R-100");
    expect(parts.body.parts[0]).toMatchObject({ model_number: "R-100-10K", stock: 42, unit_price: 12 });

    const movements = await request("/api/movements?q=試作1号");
    expect(movements.body.movements[0]).toMatchObject({ type: "OUT", quantity: 8, display_name: "テスト担当者" });
  });

  test("現在庫を超える出庫は拒否し、在庫を変えない", async () => {
    const partsBefore = await request("/api/parts?q=R-100");
    const partId = partsBefore.body.parts[0].id;
    const rejected = await request("/api/movements", {
      method: "POST",
      body: JSON.stringify({ partId, type: "OUT", quantity: 100, occurredAt: new Date().toISOString() }),
    });
    expect(rejected.response.status).toBe(409);
    expect(rejected.body.error).toContain("在庫が不足");
    const partsAfter = await request("/api/parts?q=R-100");
    expect(partsAfter.body.parts[0].stock).toBe(42);
  });

  test("実際のExcelを検証して、新規部品と既存部品を一括登録できる", async () => {
    const workbook = createXlsx([
      ["型番", "部品名", "カテゴリ", "保管場所", "単価", "発注点", "備考"],
      ["LED-BLUE-5", "青色LED 5mm", "LED", "棚 B-01", 25, 30, "砲弾型"],
      ["R-100-10K", "抵抗 10kΩ 更新", "抵抗器", "棚 A-04", 15, 25, "一括更新"],
      ["INVALID-1", "", "その他", "", 10, 0, "部品名なし"],
    ]);
    const form = new FormData();
    form.append("file", new Blob([workbook], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }), "parts.xlsx");
    const preview = await request("/api/parts/import/preview", { method: "POST", body: form });
    expect(preview.response.status, JSON.stringify(preview.body)).toBe(200);
    expect(preview.body.counts).toEqual({ new: 1, existing: 1, error: 1 });
    expect(preview.body.rows[2].errors[0]).toContain("部品名");

    const committed = await request("/api/parts/import/commit", {
      method: "POST",
      body: JSON.stringify({ rows: preview.body.rows.filter((row: any) => row.status !== "error"), duplicateMode: "update" }),
    });
    expect(committed.body).toEqual({ created: 1, updated: 1, skipped: 0 });
    const imported = await request("/api/parts?q=LED-BLUE-5");
    expect(imported.body.parts[0]).toMatchObject({ name: "青色LED 5mm", unit_price: 25, stock: 0 });
    const updated = await request("/api/parts?q=R-100-10K");
    expect(updated.body.parts[0]).toMatchObject({ name: "抵抗 10kΩ 更新", unit_price: 15, stock: 42 });
  });

  test("管理者がメンバーを追加し、そのメンバー本人の名前で入出庫履歴を残せる", async () => {
    const memberCreated = await request("/api/users", {
      method: "POST",
      body: JSON.stringify({ username: "hanako", displayName: "佐藤 花子", password: "member-password-2026" }),
    });
    expect(memberCreated.response.status).toBe(201);
    expect(memberCreated.body.user).toMatchObject({ username: "hanako", display_name: "佐藤 花子", role: "member" });

    const memberLogin = await request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username: "hanako", password: "member-password-2026" }),
    });
    expect(memberLogin.response.status).toBe(200);
    expect(memberLogin.body.user).toMatchObject({ displayName: "佐藤 花子", role: "member" });

    const forbidden = await request("/api/users");
    expect(forbidden.response.status).toBe(403);

    const parts = await request("/api/parts?q=LED-BLUE-5");
    const movement = await request("/api/movements", {
      method: "POST",
      body: JSON.stringify({ partId: parts.body.parts[0].id, type: "IN", quantity: 5, occurredAt: new Date().toISOString(), note: "花子が受入" }),
    });
    expect(movement.response.status).toBe(201);
    const history = await request("/api/movements?q=花子が受入");
    expect(history.body.movements[0]).toMatchObject({ display_name: "佐藤 花子", quantity: 5 });
  });
});

function createXlsx(rows: Array<Array<string | number>>) {
  const escape = (value: string) => value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const column = (index: number) => String.fromCharCode(65 + index);
  const sheetRows = rows.map((row, rowIndex) => `<row r="${rowIndex + 1}">${row.map((value, columnIndex) => {
    const ref = `${column(columnIndex)}${rowIndex + 1}`;
    return typeof value === "number" ? `<c r="${ref}"><v>${value}</v></c>` : `<c r="${ref}" t="inlineStr"><is><t>${escape(value)}</t></is></c>`;
  }).join("")}</row>`).join("");
  const files: Record<string, Uint8Array> = {
    "[Content_Types].xml": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>`),
    "_rels/.rels": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`),
    "xl/workbook.xml": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="部品マスタ" sheetId="1" r:id="rId1"/></sheets></workbook>`),
    "xl/_rels/workbook.xml.rels": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`),
    "xl/styles.xml": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="0"/><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts><fills count="1"><fill><patternFill patternType="none"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs></styleSheet>`),
    "xl/worksheets/sheet1.xml": strToU8(`<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${sheetRows}</sheetData></worksheet>`),
  };
  return zipSync(files);
}
