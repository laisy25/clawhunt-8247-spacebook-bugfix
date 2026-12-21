"""计费：按空间小时费率与预约时长计算金额（单位：分）。"""
from __future__ import annotations

from datetime import datetime


def duration_minutes(start_utc: datetime, end_utc: datetime) -> int:
    return int((end_utc - start_utc).total_seconds() // 60)


def booking_amount_cents(start_utc: datetime, end_utc: datetime, hourly_rate_cents: int) -> int:
    """按整笔预约的时长计费，金额四舍五入到分。"""
    minutes = duration_minutes(start_utc, end_utc)
    return int(round(minutes * hourly_rate_cents / 60))
