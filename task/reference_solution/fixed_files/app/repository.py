"""数据库访问层：预约与空间的 SQL 查询。

要点：
- 列表 / 导出按运营时区自然日筛选：预约 [start, end) 与自然日 [day_start, day_end) 有交集，
  即 start_at < day_end 且 end_at > day_start（半开区间，可直接在 SQL 里比较 UTC 文本）；
- 列表按 (start_at, id) 升序，筛选先于分页，total 与 items 使用同一组 WHERE 条件；
- 冲突判定：[start, end) 与已确认（confirmed）预约相交，排除自身；取消的预约不占用时段。
"""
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


def _where(
    *,
    space_id: int | None = None,
    status: str | None = None,
    day_start_utc: datetime | None = None,
    day_end_utc: datetime | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if space_id is not None:
        clauses.append("b.space_id = ?")
        params.append(space_id)
    if status is not None:
        clauses.append("b.status = ?")
        params.append(status)
    if day_start_utc is not None and day_end_utc is not None:
        clauses.append("b.start_at < ? AND b.end_at > ?")
        params.extend([format_utc(day_end_utc), format_utc(day_start_utc)])
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def count_bookings(
    conn,
    *,
    space_id: int | None = None,
    status: str | None = None,
    day_start_utc: datetime | None = None,
    day_end_utc: datetime | None = None,
) -> int:
    where, params = _where(
        space_id=space_id, status=status, day_start_utc=day_start_utc, day_end_utc=day_end_utc
    )
    row = conn.execute("SELECT COUNT(*) AS n FROM bookings b" + where, params).fetchone()
    return int(row["n"])


def list_bookings(
    conn,
    *,
    space_id: int | None = None,
    status: str | None = None,
    day_start_utc: datetime | None = None,
    day_end_utc: datetime | None = None,
    limit: int = 10,
    offset: int = 0,
):
    where, params = _where(
        space_id=space_id, status=status, day_start_utc=day_start_utc, day_end_utc=day_end_utc
    )
    sql = BOOKING_SELECT + where + " ORDER BY b.start_at ASC, b.id ASC LIMIT ? OFFSET ?"
    return conn.execute(sql, params + [limit, offset]).fetchall()


def iter_bookings(
    conn,
    *,
    space_id: int | None = None,
    status: str | None = None,
    day_start_utc: datetime | None = None,
    day_end_utc: datetime | None = None,
):
    where, params = _where(
        space_id=space_id, status=status, day_start_utc=day_start_utc, day_end_utc=day_end_utc
    )
    sql = BOOKING_SELECT + where + " ORDER BY b.start_at ASC, b.id ASC"
    return conn.execute(sql, params).fetchall()


def get_booking(conn, booking_id: int):
    return conn.execute(BOOKING_SELECT + " WHERE b.id = ?", (booking_id,)).fetchone()


def find_conflict(
    conn,
    *,
    space_id: int,
    start_utc: datetime,
    end_utc: datetime,
    exclude_id: int | None = None,
) -> int | None:
    """返回与 [start_utc, end_utc) 冲突的已确认预约 id；没有冲突返回 None。"""
    sql = (
        "SELECT id FROM bookings WHERE space_id = ? AND status = 'confirmed' "
        "AND start_at < ? AND end_at > ?"
    )
    params: list[Any] = [space_id, format_utc(end_utc), format_utc(start_utc)]
    if exclude_id is not None:
        sql += " AND id != ?"
        params.append(exclude_id)
    sql += " ORDER BY start_at ASC, id ASC LIMIT 1"
    row = conn.execute(sql, params).fetchone()
    return int(row["id"]) if row else None


def get_space(conn, space_id: int):
    return conn.execute(
        "SELECT id, name, hourly_rate_cents FROM spaces WHERE id = ?", (space_id,)
    ).fetchone()


def list_spaces(conn):
    return conn.execute("SELECT id, name, hourly_rate_cents FROM spaces ORDER BY id ASC").fetchall()


def insert_booking(
    conn,
    *,
    space_id: int,
    customer_name: str,
    start_at: datetime,
    end_at: datetime,
    created_at: datetime,
) -> int:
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
