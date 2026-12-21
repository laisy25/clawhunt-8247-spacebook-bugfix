"""日期时间工具。

数据库统一以 UTC 文本（YYYY-MM-DDTHH:MM:SSZ）保存时间；
运营时区为 UTC+08:00（Asia/Shanghai，无夏令时）。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from app.config import BUSINESS_TZ

UTC = timezone.utc


def parse_instant(value: str) -> datetime:
    """把 ISO-8601 字符串解析为 UTC 时间。"""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("时间不能为空")
    raw = value.strip()
    if raw.endswith("Z") or raw.endswith("z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"无法解析时间：{value!r}") from exc
    # 统一成无时区的 UTC 时间，方便入库与比较
    return dt.replace(tzinfo=None).replace(tzinfo=UTC)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_local(dt: datetime) -> datetime:
    return dt.astimezone(BUSINESS_TZ)


def local_date(dt: datetime) -> date:
    return to_local(dt).date()


def format_local_minute(dt: datetime) -> str:
    return to_local(dt).strftime("%Y-%m-%d %H:%M")


def parse_local_date(value: str) -> date:
    return date.fromisoformat(value)


def parse_month(value: str) -> tuple[date, date]:
    """解析 YYYY-MM，返回 (当月第一天, 下月第一天)。"""
    year, month = value.split("-")
    first = date(int(year), int(month), 1)
    nxt = date(first.year + (first.month == 12), (first.month % 12) + 1, 1)
    return first, nxt


def local_day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    """运营时区自然日 [day 00:00, day+1 00:00) 对应的 UTC 区间。"""
    start = datetime.combine(day, time(0, 0), tzinfo=BUSINESS_TZ).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=BUSINESS_TZ).astimezone(UTC)
    return start, end


def local_month_bounds_utc(month: str) -> tuple[date, date, datetime, datetime]:
    """返回 (当月第一天, 下月第一天, 当月 UTC 起点, 当月 UTC 终点)。"""
    first, nxt = parse_month(month)
    start, _ = local_day_bounds_utc(first)
    _, end = local_day_bounds_utc(nxt - timedelta(days=1))
    return first, nxt, start, end
