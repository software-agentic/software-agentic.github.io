import { afterAll, beforeAll, describe, expect, test } from "vitest";
import { spawn, type ChildProcess } from "node:child_process";
import { mkdtemp, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

const port = 31_000 + Math.floor(Math.random() * 1_000);
const base = `http://127.0.0.1:${port}`;
let server: ChildProcess;
let tempDirectory: string;
let cookie = "";

async function request(path: string, options: RequestInit = {}) {
  const response = await fetch(`${base}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(cookie ? { Cookie: cookie } : {}), ...options.headers },
  });
  const setCookie = response.headers.get("set-cookie");
  if (setCookie) cookie = setCookie.split(";")[0];
  return { response, body: await response.json() as Record<string, any> };
}

beforeAll(async () => {
  tempDirectory = await mkdtemp(join(tmpdir(), "parts-ledger-test-"));
  server = spawn(process.execPath, ["dist/server.js"], {
    cwd: process.cwd(),
    env: {
      ...process.env,
      PORT: String(port),
      DATABASE_URL: `file:${join(tempDirectory, "test.db")}`,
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
});
