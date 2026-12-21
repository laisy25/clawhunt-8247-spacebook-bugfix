"""独立参考模型（Oracle）。

本模块只依据 task/workspace/docs/BUSINESS_RULES.md 与 docs/API.md 的业务口径重新实现，
**不 import 被测项目的任何代码**，用于对被测实现的 HTTP / CSV / 页面输出做黑盒对照。

实现思路与参考解保持独立：
- 自然日拆段采用「逐日枚举 + 求交集」写法（参考解用游标推进）；
- 金额用整数 half-up 公式 `(minutes * rate + 30) // 60`；
- 列表 / 报表 / 导出均为纯函数，输入为 seed 的 spaces 与 bookings。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from math import ceil

TZ = timezone(timedelta(hours=8))
UTC = timezone.utc


# ---------------------------------------------------------------------------
# 基础时间工具
# ---------------------------------------------------------------------------

def parse_instant(text: str) -> datetime:
    raw = str(text).strip()
    if raw.endswith("Z") or raw.endswith("z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        raise ValueError(f"naive datetime: {text!r}")
    return dt.astimezone(UTC)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_local_minute(dt: datetime) -> str:
    return dt.astimezone(TZ).strftime("%Y-%m-%d %H:%M")


def local_date(dt: datetime) -> date:
    return dt.astimezone(TZ).date()


def local_day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time(0, 0), tzinfo=TZ).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=TZ).astimezone(UTC)
    return start, end


def month_bounds(month: str) -> tuple[date, date]:
    year_text, month_text = month.split("-")
    first = date(int(year_text), int(month_text), 1)
    nxt = date(first.year + (first.month == 12), (first.month % 12) + 1, 1)
    return first, nxt


def duration_minutes(start: datetime, end: datetime) -> int:
    return int((end - start).total_seconds() // 60)


# ---------------------------------------------------------------------------
# 计费：按运营时区自然日拆段，逐段 half-up 到分，再求和
# ---------------------------------------------------------------------------

def segment_amount_cents(minutes: int, hourly_rate_cents: int) -> int:
    return (minutes * hourly_rate_cents + 30) // 60


def split_local_days(start: datetime, end: datetime) -> list[tuple[date, int]]:
    """逐日枚举运营时区自然日，与 [start, end) 求交集。"""
    segments: list[tuple[date, int]] = []
    day = local_date(start)
    while True:
        day_start, day_end = local_day_bounds_utc(day)
        if day_start >= end:
            break
        seg_start = max(start, day_start)
        seg_end = min(end, day_end)
        if seg_end > seg_start:
            minutes = int((seg_end - seg_start).total_seconds() // 60)
            if minutes > 0:
                segments.append((day, minutes))
        day += timedelta(days=1)
    return segments


def booking_amount_cents(start: datetime, end: datetime, hourly_rate_cents: int) -> int:
    return sum(segment_amount_cents(m, hourly_rate_cents) for _, m in split_local_days(start, end))


# ---------------------------------------------------------------------------
# 过滤 / 排序 / 分页
# ---------------------------------------------------------------------------

def overlaps_day(start: datetime, end: datetime, day_text: str) -> bool:
    day = date.fromisoformat(day_text)
    day_start, day_end = local_day_bounds_utc(day)
    return start < day_end and end > day_start


def _space_map(spaces: list[dict]) -> dict[int, dict]:
    return {int(s["id"]): s for s in spaces}


def expected_row(space: dict, booking: dict) -> dict:
    start = parse_instant(booking["start_at"])
    end = parse_instant(booking["end_at"])
    rate = int(space["hourly_rate_cents"])
    return {
        "id": int(booking["id"]),
        "space_id": int(booking["space_id"]),
        "space_name": space["name"],
        "customer_name": booking["customer_name"],
        "start_at": format_utc(start),
        "end_at": format_utc(end),
        "status": booking["status"],
        "duration_minutes": duration_minutes(start, end),
        "amount_cents": booking_amount_cents(start, end, rate),
    }


def _matches(booking: dict, space_id: int | None, status: str | None, date_text: str | None) -> bool:
    if space_id is not None and int(booking["space_id"]) != int(space_id):
        return False
    if status is not None and booking["status"] != status:
        return False
    if date_text is not None:
        start = parse_instant(booking["start_at"])
        end = parse_instant(booking["end_at"])
        if not overlaps_day(start, end, date_text):
            return False
    return True


def _sorted_bookings(spaces_by_id: dict[int, dict], bookings: list[dict], *, space_id=None, status=None, date_text=None) -> list[dict]:
    rows = []
    for booking in bookings:
        if int(booking["space_id"]) not in spaces_by_id:
            continue
        if not _matches(booking, space_id, status, date_text):
            continue
        rows.append(expected_row(spaces_by_id[int(booking["space_id"])], booking))
    rows.sort(key=lambda r: (parse_instant(r["start_at"]), r["id"]))
    return rows


def expected_list(
    spaces: list[dict],
    bookings: list[dict],
    *,
    date_text: str | None = None,
    status: str | None = None,
    space_id: int | None = None,
    page: int = 1,
    page_size: int = 10,
) -> dict:
    spaces_by_id = _space_map(spaces)
    rows = _sorted_bookings(spaces_by_id, bookings, space_id=space_id, status=status, date_text=date_text)
    total = len(rows)
    pages = max(1, ceil(total / page_size)) if total else 1
    start_idx = (page - 1) * page_size
    items = rows[start_idx : start_idx + page_size]
    return {"items": items, "page": page, "page_size": page_size, "total": total, "pages": pages}


def expected_report(spaces: list[dict], bookings: list[dict], month: str) -> dict:
    spaces_by_id = _space_map(spaces)
    first, nxt = month_bounds(month)
    day_buckets: dict[str, dict] = {}
    space_buckets: dict[int, dict] = {}
    booking_ids: set[int] = set()
    for booking in bookings:
        if booking["status"] != "confirmed":
            continue
        space_id = int(booking["space_id"])
        if space_id not in spaces_by_id:
            continue
        space = spaces_by_id[space_id]
        rate = int(space["hourly_rate_cents"])
        start = parse_instant(booking["start_at"])
        end = parse_instant(booking["end_at"])
        for seg_day, minutes in split_local_days(start, end):
            if not (first <= seg_day < nxt):
                continue
            amount = segment_amount_cents(minutes, rate)
            key = seg_day.isoformat()
            day_bucket = day_buckets.setdefault(key, {"ids": set(), "minutes": 0, "amount": 0})
            day_bucket["ids"].add(int(booking["id"]))
            day_bucket["minutes"] += minutes
            day_bucket["amount"] += amount
            space_bucket = space_buckets.setdefault(
                space_id, {"ids": set(), "minutes": 0, "amount": 0}
            )
            space_bucket["ids"].add(int(booking["id"]))
            space_bucket["minutes"] += minutes
            space_bucket["amount"] += amount
            booking_ids.add(int(booking["id"]))

    by_day = [
        {
            "date": key,
            "booking_count": len(day_buckets[key]["ids"]),
            "minutes": day_buckets[key]["minutes"],
            "amount_cents": day_buckets[key]["amount"],
        }
        for key in sorted(day_buckets)
    ]
    by_space = [
        {
            "space_id": space_id,
            "space_name": spaces_by_id[space_id]["name"],
            "booking_count": len(space_buckets[space_id]["ids"]),
            "minutes": space_buckets[space_id]["minutes"],
            "amount_cents": space_buckets[space_id]["amount"],
        }
        for space_id in sorted(space_buckets)
    ]
    return {
        "month": f"{first:%Y-%m}",
        "timezone": "Asia/Shanghai",
        "booking_count": len(booking_ids),
        "total_minutes": sum(item["minutes"] for item in by_day),
        "total_amount_cents": sum(item["amount_cents"] for item in by_day),
        "by_day": by_day,
        "by_space": by_space,
    }


def expected_export(
    spaces: list[dict],
    bookings: list[dict],
    *,
    date_text: str | None = None,
    status: str | None = None,
    space_id: int | None = None,
) -> list[dict]:
    spaces_by_id = _space_map(spaces)
    rows = _sorted_bookings(spaces_by_id, bookings, space_id=space_id, status=status, date_text=date_text)
    out = []
    for row in rows:
        out.append(
            {
                "id": str(row["id"]),
                "space_id": str(row["space_id"]),
                "space_name": row["space_name"],
                "customer_name": row["customer_name"],
                "start_local": format_local_minute(parse_instant(row["start_at"])),
                "end_local": format_local_minute(parse_instant(row["end_at"])),
                "duration_minutes": str(row["duration_minutes"]),
                "amount_cents": str(row["amount_cents"]),
                "status": row["status"],
            }
        )
    return out


export_columns = [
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
