import { serve } from "@hono/node-server";
import { serveStatic } from "@hono/node-server/serve-static";
import bcrypt from "bcryptjs";
import { Hono } from "hono";
import { deleteCookie, getCookie, setCookie } from "hono/cookie";
import { createHash, randomBytes } from "node:crypto";
import { closeDatabase, getDb, initializeDatabase } from "./db.js";

type Variables = { user: { id: number; username: string; displayName: string } };
const app = new Hono<{ Variables: Variables }>();
const isProduction = process.env.WB_ENV === "production" || process.env.NODE_ENV === "production";

const tokenHash = (token: string) => createHash("sha256").update(token).digest("hex");
const text = (value: unknown, max = 500) => String(value ?? "").trim().slice(0, max);
const integer = (value: unknown) => Number.isInteger(Number(value)) ? Number(value) : NaN;

app.onError((error, c) => {
  console.error(error);
  return c.json({ error: "処理中にエラーが発生しました。時間をおいて再度お試しください。" }, 500);
});

app.get("/api/health", (c) => c.json({ status: "ok" }));

app.post("/api/auth/login", async (c) => {
  const body = await c.req.json().catch(() => ({}));
  const username = text(body.username, 100);
  const password = String(body.password ?? "");
  const db = await getDb();
  const result = await db.execute({
    sql: "SELECT id, username, display_name, password_hash FROM users WHERE username = ?",
    args: [username],
  });
  const row = result.rows[0];
  if (!row || !(await bcrypt.compare(password, String(row.password_hash)))) {
    return c.json({ error: "ユーザーIDまたはパスワードが正しくありません。" }, 401);
  }
  const token = randomBytes(32).toString("base64url");
  await db.execute({
    sql: "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, datetime('now', '+30 days'))",
    args: [tokenHash(token), Number(row.id)],
  });
  setCookie(c, "inventory_session", token, {
    httpOnly: true, sameSite: "Strict", secure: isProduction, path: "/", maxAge: 60 * 60 * 24 * 30,
  });
  return c.json({ user: { id: Number(row.id), username: row.username, displayName: row.display_name } });
});

app.use("/api/*", async (c, next) => {
  const token = getCookie(c, "inventory_session");
  if (!token) return c.json({ error: "ログインが必要です。" }, 401);
  const db = await getDb();
  const result = await db.execute({
    sql: `SELECT u.id, u.username, u.display_name FROM sessions s
          JOIN users u ON u.id = s.user_id
          WHERE s.token_hash = ? AND s.expires_at > datetime('now')`,
    args: [tokenHash(token)],
  });
  const row = result.rows[0];
  if (!row) {
    deleteCookie(c, "inventory_session", { path: "/" });
    return c.json({ error: "セッションの有効期限が切れました。" }, 401);
  }
  c.set("user", { id: Number(row.id), username: String(row.username), displayName: String(row.display_name) });
  await next();
});

app.get("/api/auth/me", (c) => c.json({ user: c.get("user") }));
app.post("/api/auth/logout", async (c) => {
  const token = getCookie(c, "inventory_session");
  if (token) await (await getDb()).execute({ sql: "DELETE FROM sessions WHERE token_hash = ?", args: [tokenHash(token)] });
  deleteCookie(c, "inventory_session", { path: "/" });
  return c.json({ ok: true });
});

app.get("/api/dashboard", async (c) => {
  const db = await getDb();
  const [summary, recent] = await Promise.all([
    db.execute(`SELECT COUNT(*) AS part_count,
      COALESCE(SUM(stock), 0) AS total_stock,
      COALESCE(SUM(stock * unit_price), 0) AS inventory_value,
      COALESCE(SUM(CASE WHEN stock <= reorder_point THEN 1 ELSE 0 END), 0) AS low_stock_count
      FROM parts WHERE is_archived = 0`),
    db.execute(`SELECT m.id, m.type, m.quantity, m.stock_after, m.occurred_at, m.note,
      p.id AS part_id, p.model_number, p.name, u.display_name
      FROM movements m JOIN parts p ON p.id = m.part_id JOIN users u ON u.id = m.user_id
      ORDER BY m.occurred_at DESC, m.id DESC LIMIT 8`),
  ]);
  return c.json({ summary: summary.rows[0], recent: recent.rows });
});

app.get("/api/parts", async (c) => {
  const q = text(c.req.query("q"), 100);
  const low = c.req.query("low") === "true";
  const db = await getDb();
  const conditions = ["is_archived = 0"];
  const args: string[] = [];
  if (q) { conditions.push("(model_number LIKE ? OR name LIKE ? OR category LIKE ? OR location LIKE ?)"); args.push(...Array(4).fill(`%${q}%`)); }
  if (low) conditions.push("stock <= reorder_point");
  const result = await db.execute({
    sql: `SELECT * FROM parts WHERE ${conditions.join(" AND ")} ORDER BY model_number COLLATE NOCASE`, args,
  });
  return c.json({ parts: result.rows });
});

app.post("/api/parts", async (c) => {
  const b = await c.req.json().catch(() => ({}));
  const modelNumber = text(b.modelNumber, 100);
  const name = text(b.name, 200);
  const unitPrice = integer(b.unitPrice);
  const reorderPoint = integer(b.reorderPoint);
  if (!modelNumber || !name || unitPrice < 0 || reorderPoint < 0) return c.json({ error: "必須項目と数値を確認してください。" }, 400);
  try {
    const result = await (await getDb()).execute({
      sql: `INSERT INTO parts (model_number, name, category, location, unit_price, reorder_point, note)
            VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING *`,
      args: [modelNumber, name, text(b.category, 100), text(b.location, 100), unitPrice, reorderPoint, text(b.note, 1000)],
    });
    return c.json({ part: result.rows[0] }, 201);
  } catch (error) {
    if (String(error).includes("UNIQUE")) return c.json({ error: "同じ型番がすでに登録されています。" }, 409);
    throw error;
  }
});

app.put("/api/parts/:id", async (c) => {
  const id = integer(c.req.param("id"));
  const b = await c.req.json().catch(() => ({}));
  const modelNumber = text(b.modelNumber, 100), name = text(b.name, 200);
  const unitPrice = integer(b.unitPrice), reorderPoint = integer(b.reorderPoint);
  if (!id || !modelNumber || !name || unitPrice < 0 || reorderPoint < 0) return c.json({ error: "入力内容を確認してください。" }, 400);
  try {
    const result = await (await getDb()).execute({
      sql: `UPDATE parts SET model_number=?, name=?, category=?, location=?, unit_price=?, reorder_point=?, note=?, updated_at=datetime('now')
            WHERE id=? AND is_archived=0 RETURNING *`,
      args: [modelNumber, name, text(b.category, 100), text(b.location, 100), unitPrice, reorderPoint, text(b.note, 1000), id],
    });
    if (!result.rows[0]) return c.json({ error: "部品が見つかりません。" }, 404);
    return c.json({ part: result.rows[0] });
  } catch (error) {
    if (String(error).includes("UNIQUE")) return c.json({ error: "同じ型番がすでに登録されています。" }, 409);
    throw error;
  }
});

app.post("/api/movements", async (c) => {
  const b = await c.req.json().catch(() => ({}));
  const partId = integer(b.partId), quantity = integer(b.quantity);
  const type = b.type === "IN" || b.type === "OUT" ? b.type : "";
  const occurredAt = text(b.occurredAt, 40);
  if (!partId || !type || quantity <= 0 || !occurredAt || Number.isNaN(Date.parse(occurredAt))) return c.json({ error: "入出庫の入力内容を確認してください。" }, 400);
  const db = await getDb();
  const tx = await db.transaction("write");
  try {
    const found = await tx.execute({ sql: "SELECT id, stock, unit_price FROM parts WHERE id=? AND is_archived=0", args: [partId] });
    const part = found.rows[0];
    if (!part) { await tx.rollback(); return c.json({ error: "部品が見つかりません。" }, 404); }
    const currentStock = Number(part.stock);
    const stockAfter = type === "IN" ? currentStock + quantity : currentStock - quantity;
    if (stockAfter < 0) { await tx.rollback(); return c.json({ error: `在庫が不足しています（現在庫: ${currentStock}）。` }, 409); }
    await tx.execute({ sql: "UPDATE parts SET stock=?, updated_at=datetime('now') WHERE id=?", args: [stockAfter, partId] });
    const inserted = await tx.execute({
      sql: `INSERT INTO movements (part_id, user_id, type, quantity, unit_price_snapshot, stock_after, note, occurred_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id`,
      args: [partId, c.get("user").id, type, quantity, Number(part.unit_price), stockAfter, text(b.note, 500), new Date(occurredAt).toISOString()],
    });
    await tx.commit();
    return c.json({ movement: { id: Number(inserted.rows[0].id), stockAfter } }, 201);
  } finally {
    tx.close();
  }
});

app.get("/api/movements", async (c) => {
  const q = text(c.req.query("q"), 100);
  const type = c.req.query("type");
  const conditions = ["1=1"], args: string[] = [];
  if (q) { conditions.push("(p.model_number LIKE ? OR p.name LIKE ? OR m.note LIKE ?)"); args.push(...Array(3).fill(`%${q}%`)); }
  if (type === "IN" || type === "OUT") { conditions.push("m.type = ?"); args.push(type); }
  const result = await (await getDb()).execute({
    sql: `SELECT m.*, p.model_number, p.name, u.display_name FROM movements m
      JOIN parts p ON p.id=m.part_id JOIN users u ON u.id=m.user_id
      WHERE ${conditions.join(" AND ")} ORDER BY m.occurred_at DESC, m.id DESC LIMIT 200`, args,
  });
  return c.json({ movements: result.rows });
});

app.use("/*", serveStatic({ root: "./dist/public" }));
app.get("*", serveStatic({ path: "./dist/public/index.html" }));

await initializeDatabase();
const port = Number(process.env.PORT || 3000);
const server = serve({ fetch: app.fetch, port }, () => console.log(`Parts Ledger listening on :${port}`));
const shutdown = async () => { server.close(); await closeDatabase(); process.exit(0); };
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);

export default app;
