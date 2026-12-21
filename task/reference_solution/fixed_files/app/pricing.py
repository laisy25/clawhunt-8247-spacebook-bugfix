"""计费：按空间小时费率与自然日拆段计算金额（单位：分）。

口径（见 docs/BUSINESS_RULES.md 第 2 节）：
- 跨运营时区零点的预约先按自然日拆段；
- 每段独立计算：分钟数 × 小时费率 ÷ 60，四舍五入到分（half-up，0.5 分进位）；
- 各段金额相加即为预约的 amount_cents；
- 全程用整数运算，避免浮点误差与银行家舍入。
"""
from __future__ import annotations

from datetime import datetime

from app.timeutil import split_local_days


def duration_minutes(start_utc: datetime, end_utc: datetime) -> int:
    return int((end_utc - start_utc).total_seconds() // 60)


def segment_amount_cents(minutes: int, hourly_rate_cents: int) -> int:
    """单段金额（分）：minutes * rate / 60，四舍五入（half-up）。

    整数实现：floor((minutes * rate + 30) / 60)。对正整数即「0.5 进位」。
    """
    if minutes < 0 or hourly_rate_cents < 0:
        raise ValueError("分钟数与费率不能为负")
    return (minutes * hourly_rate_cents + 30) // 60


def booking_amount_cents(start_utc: datetime, end_utc: datetime, hourly_rate_cents: int) -> int:
    """整笔预约金额（分）= 各自然日段金额之和。"""
    return sum(
        segment_amount_cents(minutes, hourly_rate_cents)
        for _, minutes in split_local_days(start_utc, end_utc)
    )
