"""日期时间工具。

数据库统一以 UTC 文本（YYYY-MM-DDTHH:MM:SSZ）保存时间；
运营时区为 UTC+08:00（Asia/Shanghai，无夏令时）。所有「自然日 / 自然月」按运营时区计算。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from app.config import BUSINESS_TZ

UTC = timezone.utc


def parse_instant(value: str) -> datetime:
    """把带时区偏移的 ISO-8601 字符串解析为 UTC 时间。

    规则（见 docs/BUSINESS_RULES.md）：
    - 必须带时区偏移（Z 或 +08:00 等），无时区偏移的字符串无效；
    - 必须落在整分钟（秒与微秒为 0）；
    - 统一换算为 UTC。
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("时间不能为空")
    raw = value.strip()
    if raw.endswith("Z") or raw.endswith("z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"无法解析时间：{value!r}") from exc
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("时间必须带时区偏移（如 +08:00 或 Z）")
    if dt.second != 0 or dt.microsecond != 0:
        raise ValueError("时间必须落在整分钟（秒必须为 0）")
    return dt.astimezone(UTC)


def format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_local(dt: datetime) -> datetime:
    return dt.astimezone(BUSINESS_TZ)


def local_date(dt: datetime) -> date:
    return to_local(dt).date()


def format_local_minute(dt: datetime) -> str:
    return to_local(dt).strftime("%Y-%m-%d %H:%M")


def parse_local_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"日期格式应为 YYYY-MM-DD：{value!r}") from exc


def parse_month(value: str) -> tuple[date, date]:
    """解析 YYYY-MM，返回 (当月第一天, 下月第一天)。"""
    try:
        year_text, month_text = value.split("-")
        first = date(int(year_text), int(month_text), 1)
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError(f"月份格式应为 YYYY-MM：{value!r}") from exc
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


def split_local_days(start_utc: datetime, end_utc: datetime) -> list[tuple[date, int]]:
    """把 [start, end) 在运营时区零点处拆成自然日段。

    返回 [(自然日, 分钟数)]，按时间升序；每段非空且为整分钟。
    """
    segments: list[tuple[date, int]] = []
    cursor = start_utc
    while cursor < end_utc:
        day = local_date(cursor)
        _, day_end_utc = local_day_bounds_utc(day)
        segment_end = min(end_utc, day_end_utc)
        minutes = int((segment_end - cursor).total_seconds() // 60)
        if minutes > 0:
            segments.append((day, minutes))
        cursor = segment_end
    return segments
