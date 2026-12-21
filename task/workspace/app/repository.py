"""数据库访问层：预约与空间的 SQL 查询。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.timeutil import format_utc

BOOKING_SELECT = """
SELECT b.id, b.space_id, s.name AS space_name, s.hourly_rate_cents,
       b.customer_name, b.start_at, b.end_at, b.status, b.created_at, b.cancelled_at
FROM bookings b
JOIN spaces s ON s.id = b.space_id
"""


def _where(space_id: int | None = None, status: str | None = None) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if space_id is not None:
        clauses.append("b.space_id = ?")
        params.append(space_id)
    if status is not None:
        clauses.append("b.status = ?")
        params.append(status)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def count_bookings(conn, *, space_id: int | None = None, status: str | None = None) -> int:
    where, params = _where(space_id, status)
    row = conn.execute("SELECT COUNT(*) AS n FROM bookings b" + where, params).fetchone()
    return int(row["n"])


def list_bookings(conn, *, space_id: int | None = None, status: str | None = None, limit: int = 10, offset: int = 0):
    where, params = _where(space_id, status)
    sql = BOOKING_SELECT + where + " ORDER BY b.id ASC LIMIT ? OFFSET ?"
    return conn.execute(sql, params + [limit, offset]).fetchall()


def iter_bookings(conn, *, space_id: int | None = None, status: str | None = None):
    where, params = _where(space_id, status)
    sql = BOOKING_SELECT + where + " ORDER BY b.id ASC"
    return conn.execute(sql, params).fetchall()


def get_booking(conn, booking_id: int):
    return conn.execute(BOOKING_SELECT + " WHERE b.id = ?", (booking_id,)).fetchone()


def find_conflict(conn, *, space_id: int, start_utc: datetime, end_utc: datetime) -> int | None:
    """检查同一空间是否有预约与 [start, end] 时段重叠。"""
    sql = (
        "SELECT id FROM bookings WHERE space_id = ? "
        "AND start_at >= ? AND start_at <= ? "
        "ORDER BY start_at ASC, id ASC LIMIT 1"
    )
    row = conn.execute(sql, (space_id, format_utc(start_utc), format_utc(end_utc))).fetchone()
    return int(row["id"]) if row else None


def get_space(conn, space_id: int):
    return conn.execute(
        "SELECT id, name, hourly_rate_cents FROM spaces WHERE id = ?", (space_id,)
    ).fetchone()


def list_spaces(conn):
    return conn.execute("SELECT id, name, hourly_rate_cents FROM spaces ORDER BY id ASC").fetchall()


def insert_booking(conn, *, space_id: int, customer_name: str, start_at: datetime, end_at: datetime, created_at: datetime) -> int:
    cur = conn.execute(
        "INSERT INTO bookings (space_id, customer_name, start_at, end_at, status, created_at, cancelled_at) "
        "VALUES (?, ?, ?, ?, 'confirmed', ?, NULL)",
        (space_id, customer_name, format_utc(start_at), format_utc(end_at), format_utc(created_at)),
    )
    return int(cur.lastrowid)


def update_booking(conn, booking_id: int, *, customer_name: str, start_at: datetime, end_at: datetime) -> None:
    conn.execute(
        "UPDATE bookings SET customer_name = ?, start_at = ?, end_at = ? WHERE id = ?",
        (customer_name, format_utc(start_at), format_utc(end_at), booking_id),
    )


def cancel_booking(conn, booking_id: int, cancelled_at: datetime) -> None:
    conn.execute(
        "UPDATE bookings SET status = 'cancelled', cancelled_at = ? WHERE id = ?",
        (format_utc(cancelled_at), booking_id),
    )
