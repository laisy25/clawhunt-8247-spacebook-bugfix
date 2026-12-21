"""SQLite 连接、建表与初始数据导入。

约定：
- 数据库文件路径由 APP_DB_PATH 指定（默认 data/spacebook.db）。
- 服务启动时若 spaces 表为空，则从 APP_SEED_FILE（默认 data/seed.json）导入初始数据。
- bookings.start_at / end_at 以 UTC 文本（YYYY-MM-DDTHH:MM:SSZ）保存，便于比较与索引。
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from app.config import db_path, seed_path
from app.timeutil import format_utc, parse_instant

SCHEMA = """
CREATE TABLE IF NOT EXISTS spaces (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    hourly_rate_cents INTEGER NOT NULL CHECK (hourly_rate_cents > 0)
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    space_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'cancelled')),
    created_at TEXT NOT NULL,
    cancelled_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_bookings_start ON bookings (start_at, id);
CREATE INDEX IF NOT EXISTS idx_bookings_space_start ON bookings (space_id, start_at, id);
"""


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    """写事务：BEGIN IMMEDIATE 保证冲突检查与写入在同一把写锁内完成。"""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except Exception:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def _load_seed(conn: sqlite3.Connection) -> None:
    path = seed_path()
    if not path.exists():
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    spaces = payload.get("spaces", [])
    bookings = payload.get("bookings", [])
    now = format_utc(datetime.now(timezone.utc))
    conn.execute("BEGIN IMMEDIATE")
    try:
        for space in spaces:
            conn.execute(
                "INSERT OR IGNORE INTO spaces (id, name, hourly_rate_cents) VALUES (?, ?, ?)",
                (int(space["id"]), str(space["name"]), int(space["hourly_rate_cents"])),
            )
        for booking in bookings:
            start = parse_instant(booking["start_at"])
            end = parse_instant(booking["end_at"])
            status = str(booking.get("status", "confirmed"))
            if status not in {"confirmed", "cancelled"}:
                raise ValueError(f"seed 中存在非法状态：{status}")
            cancelled_at = booking.get("cancelled_at")
            if cancelled_at:
                cancelled_at = format_utc(parse_instant(cancelled_at))
            conn.execute(
                "INSERT OR IGNORE INTO bookings "
                "(id, space_id, customer_name, start_at, end_at, status, created_at, cancelled_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    int(booking["id"]),
                    int(booking["space_id"]),
                    str(booking["customer_name"]),
                    format_utc(start),
                    format_utc(end),
                    status,
                    booking.get("created_at") or now,
                    cancelled_at,
                ),
            )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) AS n FROM spaces").fetchone()["n"]
        if count == 0:
            _load_seed(conn)
    finally:
        conn.close()
