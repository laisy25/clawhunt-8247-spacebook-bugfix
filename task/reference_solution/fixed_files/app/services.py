"""业务服务层：预约的创建、修改、取消、查询，以及月结报表与 CSV 导出。

口径以 docs/BUSINESS_RULES.md 与 docs/API.md 为准：
- 时区：运营时区 UTC+08:00；日期筛选按「与自然日有交集」；冲突按半开区间；
- 计费：按自然日拆段，每段 half-up 到分，再求和；
- 月结：只统计已确认预约落在该运营自然月内的段；写入后缓存必须失效；
- 导出：筛选与列表一致、不分页、标准 CSV 转义、本地时间按运营时区。
"""
from __future__ import annotations

import csv
import io
import math
import threading
from datetime import datetime, timezone

from app import repository as repo
from app.config import (
    BUSINESS_TZ_NAME,
    DEFAULT_PAGE_SIZE,
    MAX_CUSTOMER_NAME_LENGTH,
    MAX_PAGE_SIZE,
    MIN_DURATION_MINUTES,
    MAX_DURATION_MINUTES,
    db_path,
)
from app.db import connect, transaction
from app.errors import ApiError
from app.pricing import booking_amount_cents, duration_minutes, segment_amount_cents
from app.schemas import BookingCreate, BookingUpdate
from app.timeutil import (
    format_local_minute,
    format_utc,
    local_day_bounds_utc,
    local_month_bounds_utc,
    parse_instant,
    parse_local_date,
    split_local_days,
)

_STATUSES = {"confirmed", "cancelled"}

_cache_lock = threading.Lock()
_report_cache: dict[tuple[str, str], dict] = {}


def invalidate_report_cache() -> None:
    """任何写操作（创建 / 修改 / 取消）后清空月结缓存，保证报表反映最新数据。"""
    with _cache_lock:
        _report_cache.clear()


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
    name = value.strip()
    if not name or len(name) > MAX_CUSTOMER_NAME_LENGTH:
        raise ApiError(
            422, "VALIDATION_ERROR", f"customer_name 长度须为 1–{MAX_CUSTOMER_NAME_LENGTH} 个字符"
        )
    if "\n" in name or "\r" in name:
        raise ApiError(422, "VALIDATION_ERROR", "customer_name 不能包含换行")
    return name


def _validate_range(start_utc: datetime, end_utc: datetime) -> None:
    if end_utc <= start_utc:
        raise ApiError(422, "VALIDATION_ERROR", "结束时间必须晚于开始时间")
    minutes = duration_minutes(start_utc, end_utc)
    if minutes < MIN_DURATION_MINUTES:
        raise ApiError(422, "VALIDATION_ERROR", f"预约时长不能少于 {MIN_DURATION_MINUTES} 分钟")
    if minutes > MAX_DURATION_MINUTES:
        raise ApiError(
            422, "VALIDATION_ERROR", f"预约时长不能超过 {MAX_DURATION_MINUTES} 分钟（7 天）"
        )


def _parse_page(page: int, page_size: int) -> tuple[int, int]:
    if page < 1:
        raise ApiError(422, "VALIDATION_ERROR", "page 必须 ≥ 1")
    if page_size < 1 or page_size > MAX_PAGE_SIZE:
        raise ApiError(422, "VALIDATION_ERROR", f"page_size 须在 1–{MAX_PAGE_SIZE} 之间")
    return page, page_size


def _parse_filters(date, status):
    """解析列表 / 导出共用的筛选参数，返回 (自然日 UTC 区间起, 止, 状态, 原始日期)。"""
    day_start = day_end = None
    date_text = None
    if date is not None and str(date).strip() != "":
        date_text = str(date).strip()
        try:
            day = parse_local_date(date_text)
        except ValueError as exc:
            raise ApiError(422, "VALIDATION_ERROR", str(exc)) from exc
        day_start, day_end = local_day_bounds_utc(day)
    if status is not None and str(status).strip() != "":
        raw_status = str(status).strip()
        if raw_status not in _STATUSES:
            raise ApiError(422, "VALIDATION_ERROR", "status 只能是 confirmed 或 cancelled")
    else:
        raw_status = None
    return day_start, day_end, raw_status, date_text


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
    day_start, day_end, status, _ = _parse_filters(date, status)
    conn = connect()
    try:
        total = repo.count_bookings(
            conn, space_id=space_id, status=status, day_start_utc=day_start, day_end_utc=day_end
        )
        rows = repo.list_bookings(
            conn,
            space_id=space_id,
            status=status,
            day_start_utc=day_start,
            day_end_utc=day_end,
            limit=page_size,
            offset=(page - 1) * page_size,
        )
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
        space = repo.get_space(conn, int(payload.space_id))
        if space is None:
            raise ApiError(404, "SPACE_NOT_FOUND", f"空间 {payload.space_id} 不存在")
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
    invalidate_report_cache()
    return serialize_booking(image)


def update_booking(booking_id: int, payload: BookingUpdate) -> dict:
    conn = connect()
    try:
        with transaction(conn):
            row = repo.get_booking(conn, booking_id)
            if row is None:
                raise ApiError(404, "BOOKING_NOT_FOUND", f"预约 #{booking_id} 不存在")
            if row["status"] == "cancelled":
                raise ApiError(409, "BOOKING_CANCELLED", f"预约 #{booking_id} 已取消，不能修改")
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
                    conn,
                    space_id=int(row["space_id"]),
                    start_utc=start_utc,
                    end_utc=end_utc,
                    exclude_id=booking_id,
                )
                if conflict_id is not None:
                    raise ApiError(409, "SLOT_CONFLICT", f"该时段与预约 #{conflict_id} 冲突，请更换时间或空间")
            repo.update_booking(conn, booking_id, customer_name=name, start_at=start_utc, end_at=end_utc)
            image = repo.get_booking(conn, booking_id)
    finally:
        conn.close()
    invalidate_report_cache()
    return serialize_booking(image)


def cancel_booking(booking_id: int) -> dict:
    changed = False
    conn = connect()
    try:
        with transaction(conn):
            row = repo.get_booking(conn, booking_id)
            if row is None:
                raise ApiError(404, "BOOKING_NOT_FOUND", f"预约 #{booking_id} 不存在")
            if row["status"] != "cancelled":
                repo.cancel_booking(conn, booking_id, datetime.now(timezone.utc).replace(microsecond=0))
                changed = True
            image = repo.get_booking(conn, booking_id)
    finally:
        conn.close()
    if changed:
        invalidate_report_cache()
    return serialize_booking(image)


# ---------------------------------------------------------------------------
# 月结报表
# ---------------------------------------------------------------------------

def monthly_report(month: str) -> dict:
    raw_month = str(month).strip()
    try:
        first_day, next_day, month_start_utc, month_end_utc = local_month_bounds_utc(raw_month)
    except (ValueError, TypeError):
        raise ApiError(422, "VALIDATION_ERROR", f"month 格式应为 YYYY-MM：{raw_month!r}") from None

    cache_key = (str(db_path()), f"{first_day:%Y-%m}")
    with _cache_lock:
        cached = _report_cache.get(cache_key)
    if cached is not None:
        return cached

    conn = connect()
    try:
        rows = repo.iter_bookings(conn, day_start_utc=month_start_utc, day_end_utc=month_end_utc)
    finally:
        conn.close()

    by_day: dict[str, dict] = {}
    by_space: dict[int, dict] = {}
    all_booking_ids: set[int] = set()
    for row in rows:
        if row["status"] != "confirmed":
            continue
        start = _parse_stored(row["start_at"])
        end = _parse_stored(row["end_at"])
        rate = int(row["hourly_rate_cents"])
        space_id = int(row["space_id"])
        for seg_day, minutes in split_local_days(start, end):
            if seg_day < first_day or seg_day >= next_day:
                continue
            amount = segment_amount_cents(minutes, rate)
            day_key = seg_day.isoformat()
            day_entry = by_day.setdefault(
                day_key, {"date": day_key, "booking_ids": set(), "minutes": 0, "amount_cents": 0}
            )
            day_entry["booking_ids"].add(int(row["id"]))
            day_entry["minutes"] += minutes
            day_entry["amount_cents"] += amount

            space_entry = by_space.setdefault(
                space_id,
                {
                    "space_id": space_id,
                    "space_name": row["space_name"],
                    "booking_ids": set(),
                    "minutes": 0,
                    "amount_cents": 0,
                },
            )
            space_entry["booking_ids"].add(int(row["id"]))
            space_entry["minutes"] += minutes
            space_entry["amount_cents"] += amount
            all_booking_ids.add(int(row["id"]))

    by_day_list = [
        {
            "date": entry["date"],
            "booking_count": len(entry["booking_ids"]),
            "minutes": entry["minutes"],
            "amount_cents": entry["amount_cents"],
        }
        for _, entry in sorted(by_day.items())
    ]
    by_space_list = [
        {
            "space_id": entry["space_id"],
            "space_name": entry["space_name"],
            "booking_count": len(entry["booking_ids"]),
            "minutes": entry["minutes"],
            "amount_cents": entry["amount_cents"],
        }
        for _, entry in sorted(by_space.items())
    ]
    report = {
        "month": f"{first_day:%Y-%m}",
        "timezone": BUSINESS_TZ_NAME,
        "booking_count": len(all_booking_ids),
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
    day_start, day_end, status, _ = _parse_filters(date, status)
    conn = connect()
    try:
        rows = repo.iter_bookings(
            conn,
            space_id=space_id,
            status=status,
            day_start_utc=day_start,
            day_end_utc=day_end,
        )
        records = [serialize_booking(row) for row in rows]
    finally:
        conn.close()

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(EXPORT_COLUMNS)
    for rec in records:
        start = _parse_stored(rec["start_at"])
        end = _parse_stored(rec["end_at"])
        writer.writerow(
            [
                rec["id"],
                rec["space_id"],
                rec["space_name"],
                rec["customer_name"],
                format_local_minute(start),
                format_local_minute(end),
                rec["duration_minutes"],
                rec["amount_cents"],
                rec["status"],
            ]
        )
    return buf.getvalue()
