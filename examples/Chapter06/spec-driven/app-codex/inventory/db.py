import sqlite3

import click
from flask import current_app, g
from werkzeug.security import generate_password_hash


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0 CHECK(is_admin IN (0,1)),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS parts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    model_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
    unit_price INTEGER NOT NULL DEFAULT 0 CHECK(unit_price >= 0),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS stock_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    part_id INTEGER NOT NULL REFERENCES parts(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK(kind IN ('IN','OUT')),
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_parts_model_name ON parts(model_number, name);
CREATE INDEX IF NOT EXISTS idx_tx_recent ON stock_transactions(occurred_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_tx_part_kind ON stock_transactions(part_id, kind);
"""


def get_db():
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=NORMAL")
        connection.execute("PRAGMA busy_timeout=10000")
        g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    get_db().executescript(SCHEMA)


def password_hash(password):
    return generate_password_hash(password, method="pbkdf2:sha256:600000")


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("データベースを初期化しました。")


@click.command("create-admin")
@click.argument("username")
@click.password_option(confirmation_prompt=True)
def create_admin_command(username, password):
    if not username.strip():
        raise click.ClickException("ユーザー名は必須です。")
    if len(password) < 6:
        raise click.ClickException("パスワードは6文字以上にしてください。")
    try:
        connection = get_db()
        connection.execute(
            "INSERT INTO users(username,password_hash,is_admin) VALUES(?,?,1)",
            (username.strip(), password_hash(password)),
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        raise click.ClickException("同じユーザー名が既にあります。") from exc
    click.echo(f"管理者 {username.strip()} を作成しました。")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(create_admin_command)
