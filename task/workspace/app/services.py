"""业务服务层：预约的创建、修改、取消、查询，以及月结报表与 CSV 导出。"""
from __future__ import annotations

import math
import threading
from datetime import datetime, timezone

from app import repository as repo
from app.config import (
    BUSINESS_TZ_NAME,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    MAX_CUSTOMER_NAME_LENGTH,
    db_path,
)
from app.db import connect, transaction
from app.errors import ApiError
from app.pricing import booking_amount_cents, duration_minutes
from app.schemas import BookingCreate, BookingUpdate
from app.timeutil import (
    format_local_minute,
    format_utc,
    local_month_bounds_utc,
    parse_instant,
    parse_local_date,
)

_STATUSES = {"confirmed", "cancelled"}

_cache_lock = threading.Lock()
_report_cache: dict[tuple[str, str], dict] = {}


# ---------------------------------------------------------------------------
# 序列化与校验
# ---------------------------------------------------------------------------

def _parse_stored(value: str) -> datetime:
    return parse_instant(value)


def serialize_space(row) -> dict:
    return {
        "id": int(row["id"]),
        "name": row["name"],
        "hourly_rate_cents": int(row["hourly_rate_cents"]),
    }


def serialize_booking(row) -> dict:
    start = _parse_stored(row["start_at"])
    end = _parse_stored(row["end_at"])
    rate = int(row["hourly_rate_cents"])
    return {
        "id": int(row["id"]),
        "space_id": int(row["space_id"]),
        "space_name": row["space_name"],
        "customer_name": row["customer_name"],
        "start_at": format_utc(start),
        "end_at": format_utc(end),
        "status": row["status"],
        "duration_minutes": duration_minutes(start, end),
        "amount_cents": booking_amount_cents(start, end, rate),
        "created_at": row["created_at"],
        "cancelled_at": row["cancelled_at"],
    }


def _parse_instant_field(value, field: str) -> datetime:
    try:
        return parse_instant(value)
    except ValueError as exc:
        raise ApiError(422, "VALIDATION_ERROR", f"{field}: {exc}") from exc


def _normalize_customer_name(value) -> str:
    if not isinstance(value, str):
        raise ApiError(422, "VALIDATION_ERROR", "customer_name 必须是字符串")
    return value.strip()


def _validate_range(start_utc: datetime, end_utc: datetime) -> None:
    if end_utc <= start_utc:
        raise ApiError(422, "VALIDATION_ERROR", "结束时间必须晚于开始时间")


def _parse_page(page: int, page_size: int) -> tuple[int, int]:
    if page < 1:
        raise ApiError(422, "VALIDATION_ERROR", "page 必须 ≥ 1")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise ApiError(422, "VALIDATION_ERROR", f"page_size 须在 1–{MAX_PAGE_SIZE} 之间")
    return page, page_size


def _parse_filters(date, status):
    if date is not None and str(date).strip() != "":
        raw_date = str(date).strip()
        try:
            parse_local_date(raw_date)
        except ValueError as exc:
            raise ApiError(422, "VALIDATION_ERROR", f"date 格式应为 YYYY-MM-DD：{raw_date!r}") from exc
    else:
        raw_date = None
    if status is not None and str(status).strip() != "":
        raw_status = str(status).strip()
        if raw_status not in _STATUSES:
            raise ApiError(422, "VALIDATION_ERROR", "status 只能是 confirmed 或 cancelled")
    else:
        raw_status = None
    return raw_date, raw_status


# ---------------------------------------------------------------------------
# 空间
# ---------------------------------------------------------------------------

def list_spaces() -> list[dict]:
    conn = connect()
    try:
        return [serialize_space(row) for row in repo.list_spaces(conn)]
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 预约：查询
# ---------------------------------------------------------------------------

def get_booking(booking_id: int) -> dict:
    conn = connect()
    try:
        row = repo.get_booking(conn, booking_id)
        if row is None:
            raise ApiError(404, "BOOKING_NOT_FOUND", f"预约 #{booking_id} 不存在")
        return serialize_booking(row)
    finally:
        conn.close()


def list_bookings(*, date=None, status=None, space_id=None, page: int = 1, page_size: int = DEFAULT_PAGE_SIZE) -> dict:
    page, page_size = _parse_page(page, page_size)
    date_text, status = _parse_filters(date, status)
    conn = connect()
    try:
        total = repo.count_bookings(conn, space_id=space_id, status=status)
        rows = repo.list_bookings(
            conn, space_id=space_id, status=status, limit=page_size, offset=(page - 1) * page_size
        )
        if date_text is not None:
            rows = [row for row in rows if row["start_at"][:10] == date_text]
        items = [serialize_booking(row) for row in rows]
    finally:
        conn.close()
    pages = max(1, math.ceil(total / page_size)) if total else 1
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": pages}


# ---------------------------------------------------------------------------
# 预约：写入
# ---------------------------------------------------------------------------

def create_booking(payload: BookingCreate) -> dict:
    name = _normalize_customer_name(payload.customer_name)
    start_utc = _parse_instant_field(payload.start_at, "start_at")
    end_utc = _parse_instant_field(payload.end_at, "end_at")
    _validate_range(start_utc, end_utc)
    conn = connect()
    try:
        with transaction(conn):
            conflict_id = repo.find_conflict(
                conn, space_id=int(payload.space_id), start_utc=start_utc, end_utc=end_utc
            )
            if conflict_id is not None:
                raise ApiError(409, "SLOT_CONFLICT", f"该时段与预约 #{conflict_id} 冲突，请更换时间或空间")
            now = datetime.now(timezone.utc).replace(microsecond=0)
            booking_id = repo.insert_booking(
                conn,
                space_id=int(payload.space_id),
                customer_name=name,
                start_at=start_utc,
                end_at=end_utc,
                created_at=now,
            )
            image = repo.get_booking(conn, booking_id)
    finally:
        conn.close()
    return serialize_booking(image)


def update_booking(booking_id: int, payload: BookingUpdate) -> dict:
    conn = connect()
    try:
        with transaction(conn):
            row = repo.get_booking(conn, booking_id)
            if row is None:
                raise ApiError(404, "BOOKING_NOT_FOUND", f"预约 #{booking_id} 不存在")
            name = row["customer_name"]
            if payload.customer_name is not None:
                name = _normalize_customer_name(payload.customer_name)
            start_utc = (
                _parse_instant_field(payload.start_at, "start_at")
                if payload.start_at is not None
                else _parse_stored(row["start_at"])
            )
            end_utc = (
                _parse_instant_field(payload.end_at, "end_at")
                if payload.end_at is not None
                else _parse_stored(row["end_at"])
            )
            if payload.start_at is not None or payload.end_at is not None:
                _validate_range(start_utc, end_utc)
                conflict_id = repo.find_conflict(
                    conn, space_id=int(row["space_id"]), start_utc=start_utc, end_utc=end_utc
                )
                if conflict_id is not None:
                    raise ApiError(409, "SLOT_CONFLICT", f"该时段与预约 #{conflict_id} 冲突，请更换时间或空间")
            repo.update_booking(conn, booking_id, customer_name=name, start_at=start_utc, end_at=end_utc)
            image = repo.get_booking(conn, booking_id)
    finally:
        conn.close()
    return serialize_booking(image)


def cancel_booking(booking_id: int) -> dict:
    conn = connect()
    try:
        with transaction(conn):
            row = repo.get_booking(conn, booking_id)
            if row is None:
                raise ApiError(404, "BOOKING_NOT_FOUND", f"预约 #{booking_id} 不存在")
            if row["status"] != "cancelled":
                repo.cancel_booking(conn, booking_id, datetime.now(timezone.utc).replace(microsecond=0))
            image = repo.get_booking(conn, booking_id)
    finally:
        conn.close()
    return serialize_booking(image)


# ---------------------------------------------------------------------------
# 月结报表
# ---------------------------------------------------------------------------

def monthly_report(month: str) -> dict:
    raw_month = str(month).strip()
    try:
        first_day, next_day, _, _ = local_month_bounds_utc(raw_month)
    except (ValueError, TypeError):
        raise ApiError(422, "VALIDATION_ERROR", f"month 格式应为 YYYY-MM：{raw_month!r}") from None
    cache_key = (str(db_path()), f"{first_day:%Y-%m}")
    with _cache_lock:
        cached = _report_cache.get(cache_key)
    if cached is not None:
        return cached

    month_start_text = f"{first_day:%Y-%m}-01T00:00:00Z"
    month_end_text = f"{next_day:%Y-%m}-01T00:00:00Z"
    conn = connect()
    try:
        rows = conn.execute(
            repo.BOOKING_SELECT
            + " WHERE b.status = 'confirmed' AND b.start_at >= ? AND b.start_at < ? ORDER BY b.id ASC",
            (month_start_text, month_end_text),
        ).fetchall()
    finally:
        conn.close()

    by_day: dict[str, dict] = {}
    by_space: dict[int, dict] = {}
    booking_count = 0
    for row in rows:
        start = _parse_stored(row["start_at"])
        end = _parse_stored(row["end_at"])
        rate = int(row["hourly_rate_cents"])
        minutes = duration_minutes(start, end)
        amount = booking_amount_cents(start, end, rate)
        day_key = row["start_at"][:10]
        space_id = int(row["space_id"])
        booking_count += 1

        day_entry = by_day.setdefault(
            day_key, {"date": day_key, "booking_count": 0, "minutes": 0, "amount_cents": 0}
        )
        day_entry["booking_count"] += 1
        day_entry["minutes"] += minutes
        day_entry["amount_cents"] += amount

        space_entry = by_space.setdefault(
            space_id,
            {
                "space_id": space_id,
                "space_name": row["space_name"],
                "booking_count": 0,
                "minutes": 0,
                "amount_cents": 0,
            },
        )
        space_entry["booking_count"] += 1
        space_entry["minutes"] += minutes
        space_entry["amount_cents"] += amount

    by_day_list = [by_day[key] for key in sorted(by_day)]
    by_space_list = [by_space[key] for key in sorted(by_space)]
    report = {
        "month": f"{first_day:%Y-%m}",
        "timezone": BUSINESS_TZ_NAME,
        "booking_count": booking_count,
        "total_minutes": sum(entry["minutes"] for entry in by_day_list),
        "total_amount_cents": sum(entry["amount_cents"] for entry in by_day_list),
        "by_day": by_day_list,
        "by_space": by_space_list,
    }
    with _cache_lock:
        _report_cache[cache_key] = report
    return report


# ---------------------------------------------------------------------------
# CSV 导出
# ---------------------------------------------------------------------------

EXPORT_COLUMNS = [
    "id",
    "space_id",
    "space_name",
    "customer_name",
    "start_local",
    "end_local",
    "duration_minutes",
    "amount_cents",
    "status",
]


def export_bookings_csv(*, date=None, status=None, space_id=None) -> str:
    date_text, _ = _parse_filters(date, status)
    conn = connect()
    try:
        rows = repo.iter_bookings(conn, space_id=space_id)
        if date_text is not None:
            rows = [row for row in rows if row["start_at"][:10] == date_text]
        records = [serialize_booking(row) for row in rows]
    finally:
        conn.close()

    lines = [",".join(EXPORT_COLUMNS)]
    for rec in records:
        start_local = rec["start_at"][:16].replace("T", " ")
        end_local = rec["end_at"][:16].replace("T", " ")
        lines.append(
            ",".join(
                [
                    str(rec["id"]),
                    str(rec["space_id"]),
                    rec["space_name"],
                    rec["customer_name"],
                    start_local,
                    end_local,
                    str(rec["duration_minutes"]),
                    str(rec["amount_cents"]),
                    rec["status"],
                ]
            )
        )
    return "\n".join(lines) + "\n"
