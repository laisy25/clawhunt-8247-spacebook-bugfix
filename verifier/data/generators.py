"""运行时生成 verifier 专用 fixture（属性测试与性能测试），不依赖 workspace 的 data/seed.json。

- property_seed：包含跨月、跨零点、月首凌晨、半分钟进位、取消预约、同开始时间并列等边界组合，
  预约 id 按插入顺序分配（与时间顺序不一致），用于验证排序 / 筛选 / 拆段 / 报表 / 导出。
- perf_seed：3000 条随机预约，用于报表 / 导出 / 列表的耗时与正确性检查。
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=8))
UTC = timezone.utc

SPACES = [
    {"id": 1, "name": "静音工位 A-01", "hourly_rate_cents": 4850},
    {"id": 2, "name": "静音工位 A-02", "hourly_rate_cents": 4850},
    {"id": 3, "name": "会议室·青竹（6 人）", "hourly_rate_cents": 12800},
    {"id": 4, "name": "会议室·远山（12 人）", "hourly_rate_cents": 16800},
]

NAMES = [
    "陈一诺（示例）",
    "星澜设计工作室",
    "青禾科技, 行政部",
    "周予安（示例）",
    "林知夏（示例）",
    '青禾"工作室"',
    "远山咨询（示例）",
    "星河传媒, 市场部",
]


def _utc_text(local_dt: datetime) -> str:
    return local_dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


# (space_id, 本地开始, 本地结束, status)
_FORCED = [
    (2, "2026-12-01 00:30", "2026-12-01 02:00", "confirmed"),  # 月首凌晨（UTC 属 11 月）
    (1, "2026-12-30 22:00", "2026-12-31 02:00", "confirmed"),  # 跨零点
    (1, "2026-12-31 23:45", "2027-01-01 00:15", "confirmed"),  # 跨月 + 15+15 半分钟进位
    (2, "2026-12-31 23:57", "2027-01-01 00:27", "confirmed"),  # 跨月 + 3+27 拆段
    (4, "2027-01-01 00:05", "2027-01-01 00:35", "confirmed"),  # 月首凌晨
    (3, "2027-01-31 23:00", "2027-02-01 01:00", "confirmed"),  # 跨月（1 月 → 2 月）
    (3, "2026-12-15 10:00", "2026-12-15 10:30", "confirmed"),  # 最短 30 分钟
    (4, "2026-12-20 09:00", "2026-12-20 12:30", "confirmed"),  # 210 分钟
    (2, "2026-12-05 10:00", "2026-12-05 11:00", "cancelled"),  # 取消预约不占时段
    (4, "2027-01-10 14:00", "2027-01-10 15:00", "cancelled"),
]


def property_seed(seed: int = 8247) -> dict:
    rng = random.Random(seed)
    bookings: list[dict] = []

    def add(space_id: int, start_local: datetime, end_local: datetime, status: str, customer: str) -> None:
        booking_id = 501 + len(bookings)
        item = {
            "id": booking_id,
            "space_id": space_id,
            "customer_name": customer,
            "start_at": _utc_text(start_local),
            "end_at": _utc_text(end_local),
            "status": status,
            "created_at": (datetime(2026, 11, 20, 3, 0, tzinfo=UTC) + timedelta(minutes=booking_id)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "cancelled_at": None,
        }
        if status == "cancelled":
            item["cancelled_at"] = (
                datetime(2026, 11, 20, 4, 0, tzinfo=UTC) + timedelta(minutes=booking_id)
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
        bookings.append(item)

    def conflicts(space_id: int, start_local: datetime, end_local: datetime) -> bool:
        start_utc = start_local.astimezone(UTC)
        end_utc = end_local.astimezone(UTC)
        for existing in bookings:
            if int(existing["space_id"]) != space_id:
                continue
            ex_start = _parse(existing["start_at"])
            ex_end = _parse(existing["end_at"])
            if start_utc < ex_end and end_utc > ex_start:
                return True
        return False

    for space_id, ls, le, status in _FORCED:
        start_local = datetime.strptime(ls, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        end_local = datetime.strptime(le, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        add(space_id, start_local, end_local, status, rng.choice(NAMES))

    # 随机补充：每个空间 10 条，覆盖 2026-12 / 2027-01 / 2027-02
    for space_id in (1, 2, 3, 4):
        added = 0
        attempts = 0
        while added < 10 and attempts < 500:
            attempts += 1
            year = 2026 if rng.random() < 0.45 else 2027
            month = rng.choice([12, 1, 2]) if year == 2027 else 12
            day = rng.choice(list(range(1, 29)))
            hour = rng.choice([8, 9, 10, 11, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23])
            minute = rng.choice([0, 7, 15, 23, 30, 37, 45, 52])
            duration = rng.choice([30, 45, 60, 90, 120, 150, 180, 240])
            start_local = datetime(year, month, day, hour, minute, tzinfo=TZ)
            end_local = start_local + timedelta(minutes=duration)
            if conflicts(space_id, start_local, end_local):
                continue
            status = "cancelled" if rng.random() < 0.16 else "confirmed"
            add(space_id, start_local, end_local, status, rng.choice(NAMES))
            added += 1

    return {"spaces": [dict(s) for s in SPACES], "bookings": bookings}


def perf_seed(n: int = 3000, seed: int = 8247) -> dict:
    rng = random.Random(seed)
    bookings = []
    base = datetime(2026, 7, 1, 0, 0, tzinfo=UTC)
    for index in range(n):
        space_id = rng.choice([1, 2, 3, 4])
        start_utc = base + timedelta(minutes=rng.randrange(0, 184 * 24 * 60))
        duration = rng.choice([30, 45, 60, 90, 120, 150, 180, 240])
        end_utc = start_utc + timedelta(minutes=duration)
        status = "cancelled" if rng.random() < 0.1 else "confirmed"
        bookings.append(
            {
                "id": index + 1,
                "space_id": space_id,
                "customer_name": rng.choice(NAMES),
                "start_at": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end_at": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "status": status,
                "created_at": (datetime(2026, 6, 30, 0, 0, tzinfo=UTC) + timedelta(minutes=index)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "cancelled_at": (
                    (datetime(2026, 6, 30, 1, 0, tzinfo=UTC) + timedelta(minutes=index)).strftime(
                        "%Y-%m-%dT%H:%M:%SZ"
                    )
                    if status == "cancelled"
                    else None
                ),
            }
        )
    return {"spaces": [dict(s) for s in SPACES], "bookings": bookings}
