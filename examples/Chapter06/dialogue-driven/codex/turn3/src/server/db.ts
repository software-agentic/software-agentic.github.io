import { createClient, type Client, type InStatement } from "@libsql/client";
import bcrypt from "bcryptjs";
import { mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";

let client: Client | undefined;

function databaseUrl() {
  return process.env.DATABASE_URL || "file:./data/inventory.db";
}

export async function getDb() {
  if (client) return client;
  const url = databaseUrl();
  if (url.startsWith("file:")) {
    const path = url.slice(5).split("?")[0];
    await mkdir(dirname(resolve(path)), { recursive: true });
  }
  client = createClient({ url, timeout: 5_000 });
  await client.execute("PRAGMA foreign_keys = ON");
  return client;
}

export async function initializeDatabase() {
  const db = await getDb();
  const statements: InStatement[] = [
    `CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT NOT NULL UNIQUE,
      display_name TEXT NOT NULL,
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL DEFAULT 'member' CHECK(role IN ('admin', 'member')),
      is_active INTEGER NOT NULL DEFAULT 1,
      created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )`,
    `CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )`,
    `CREATE TABLE IF NOT EXISTS parts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      model_number TEXT NOT NULL UNIQUE,
      name TEXT NOT NULL,
      category TEXT NOT NULL DEFAULT '',
      location TEXT NOT NULL DEFAULT '',
      unit_price INTEGER NOT NULL DEFAULT 0 CHECK(unit_price >= 0),
      stock INTEGER NOT NULL DEFAULT 0 CHECK(stock >= 0),
      reorder_point INTEGER NOT NULL DEFAULT 0 CHECK(reorder_point >= 0),
      note TEXT NOT NULL DEFAULT '',
      is_archived INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )`,
    `CREATE TABLE IF NOT EXISTS movements (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      part_id INTEGER NOT NULL REFERENCES parts(id),
      user_id INTEGER NOT NULL REFERENCES users(id),
      type TEXT NOT NULL CHECK(type IN ('IN', 'OUT')),
      quantity INTEGER NOT NULL CHECK(quantity > 0),
      unit_price_snapshot INTEGER NOT NULL CHECK(unit_price_snapshot >= 0),
      stock_after INTEGER NOT NULL CHECK(stock_after >= 0),
      note TEXT NOT NULL DEFAULT '',
      occurred_at TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT (datetime('now'))
    )`,
    "CREATE INDEX IF NOT EXISTS idx_movements_part_created ON movements(part_id, occurred_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_movements_created ON movements(occurred_at DESC)",
  ];
  await db.batch(statements, "write");

  const userColumns = await db.execute("PRAGMA table_info(users)");
  const columnNames = new Set(userColumns.rows.map(row => String(row.name)));
  if (!columnNames.has("role")) await db.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'member'");
  if (!columnNames.has("is_active")) await db.execute("ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1");

  const username = process.env.ADMIN_USERNAME || "admin";
  const found = await db.execute({ sql: "SELECT id FROM users WHERE username = ?", args: [username] });
  if (found.rows.length === 0) {
    const password = process.env.ADMIN_PASSWORD || (process.env.WB_ENV === "production" ? "" : "inventory123");
    if (!password) throw new Error("ADMIN_PASSWORD is required for the initial production user.");
    const passwordHash = await bcrypt.hash(password, 12);
    await db.execute({
      sql: "INSERT INTO users (username, display_name, password_hash, role) VALUES (?, ?, ?, 'admin')",
      args: [username, process.env.ADMIN_DISPLAY_NAME || "在庫管理者", passwordHash],
    });
  } else {
    await db.execute({ sql: "UPDATE users SET role='admin', is_active=1 WHERE username=?", args: [username] });
  }
}

export async function closeDatabase() {
  client?.close();
  client = undefined;
}
