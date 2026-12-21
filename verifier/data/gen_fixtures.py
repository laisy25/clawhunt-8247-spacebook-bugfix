"""生成 verifier 的静态 fixture：seed_api.json 与 seed_e2e.json。

seed_api.json 覆盖时区 / 跨零点 / 跨月 / 拆段进位 / 并列开始时间 / 取消预约 / 含逗号与引号的客户名；
seed_e2e.json 的预约 id 故意不与时间顺序一致，用于页面排序、分页与跨时区展示检查。

全部数据为虚构示例，不含真实生产数据、个人信息或凭证。

用法：
    python verifier/data/gen_fixtures.py
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
UTC = timezone.utc
DATA_DIR = Path(__file__).resolve().parent

SPACES = [
    {"id": 1, "name": "静音工位 A-01", "hourly_rate_cents": 4850},
    {"id": 2, "name": "静音工位 A-02", "hourly_rate_cents": 4850},
    {"id": 3, "name": "会议室·青竹（6 人）", "hourly_rate_cents": 12800},
    {"id": 4, "name": "会议室·远山（12 人）", "hourly_rate_cents": 16800},
]

API_BOOKINGS = [
    (101, 1, "陈一诺（示例）", "2026-12-30 09:00", "2026-12-30 11:00", "confirmed"),
    (102, 1, "星澜设计工作室", "2026-12-30 22:00", "2026-12-31 02:00", "confirmed"),
    (103, 2, "青禾科技, 行政部", "2026-12-31 00:30", "2026-12-31 02:00", "confirmed"),
    (104, 3, "远山咨询（示例）", "2026-12-31 23:00", "2027-01-01 01:00", "confirmed"),
    (105, 1, "青禾科技, 行政部", "2026-12-31 23:45", "2027-01-01 00:15", "confirmed"),
    (106, 3, "周予安（示例）", "2026-12-29 10:00", "2026-12-29 12:00", "confirmed"),
    (107, 2, "林知夏（示例）", "2026-12-29 14:00", "2026-12-29 15:30", "confirmed"),
    (108, 4, "星河传媒, 市场部", "2026-12-29 09:00", "2026-12-29 10:00", "confirmed"),
    (109, 1, '青禾"工作室"', "2026-12-29 16:00", "2026-12-29 17:00", "confirmed"),
    (110, 4, "陈一诺（示例）", "2026-12-30 14:00", "2026-12-30 16:00", "confirmed"),
    (111, 3, "星澜设计工作室", "2026-12-30 10:00", "2026-12-30 11:30", "confirmed"),
    (112, 1, "周予安（示例）", "2026-12-31 09:00", "2026-12-31 10:00", "confirmed"),
    (113, 2, "林知夏（示例）", "2026-12-31 10:00", "2026-12-31 12:00", "confirmed"),
    (114, 1, "陈一诺（示例）", "2027-01-01 00:30", "2027-01-01 02:00", "confirmed"),
    (115, 3, "远山咨询（示例）", "2026-12-29 13:00", "2026-12-29 14:00", "confirmed"),
    (116, 2, "青禾科技, 行政部", "2026-12-30 09:00", "2026-12-30 10:00", "confirmed"),
    (117, 4, "林知夏（示例）", "2027-01-01 10:00", "2027-01-01 12:00", "confirmed"),
    (118, 1, "星河传媒, 市场部", "2026-12-29 11:00", "2026-12-29 12:00", "confirmed"),
    (119, 2, "周予安（示例）", "2026-12-29 10:00", "2026-12-29 11:00", "confirmed"),
    (120, 1, "林知夏（示例）", "2026-12-30 15:00", "2026-12-30 16:00", "cancelled"),
    (121, 3, "青禾科技, 行政部", "2026-12-31 14:00", "2026-12-31 15:00", "cancelled"),
    (122, 2, "星河传媒, 市场部", "2026-12-29 09:00", "2026-12-29 09:30", "cancelled"),
    (123, 3, "陈一诺（示例）", "2027-01-02 09:00", "2027-01-02 09:30", "confirmed"),
    (124, 2, "周予安（示例）", "2026-12-30 23:57", "2026-12-31 00:27", "confirmed"),
]

# 注意：e2e 预约 id 与开始时间顺序故意不一致（301 是 11:00 的预约，302 才是当天最早的 08:00）
E2E_BOOKINGS = [
    (301, 4, "周予安（示例）", "2026-12-30 11:00", "2026-12-30 12:00", "confirmed"),
    (302, 1, "星澜设计工作室", "2026-12-30 08:00", "2026-12-30 09:00", "confirmed"),
    (303, 2, "林知夏（示例）", "2026-12-30 10:30", "2026-12-30 11:30", "confirmed"),
    (304, 3, "陈一诺（示例）", "2026-12-30 09:00", "2026-12-30 10:00", "confirmed"),
    (305, 1, "星河传媒, 市场部", "2026-12-30 13:00", "2026-12-30 14:00", "confirmed"),
    (306, 2, "青禾科技, 行政部", "2026-12-30 08:30", "2026-12-30 09:30", "confirmed"),
    (307, 4, "远山咨询（示例）", "2026-12-30 15:00", "2026-12-30 16:00", "confirmed"),
    (308, 1, '青禾"工作室"', "2026-12-30 10:00", "2026-12-30 11:00", "confirmed"),
    (309, 3, "周予安（示例）", "2026-12-30 14:00", "2026-12-30 15:00", "confirmed"),
    (310, 2, "星澜设计工作室", "2026-12-30 13:30", "2026-12-30 14:30", "confirmed"),
    (311, 1, "林知夏（示例）", "2026-12-30 16:00", "2026-12-30 17:00", "confirmed"),
    (312, 2, "陈一诺（示例）", "2026-12-30 17:00", "2026-12-30 18:00", "confirmed"),
    (313, 1, "远山咨询（示例）", "2026-12-30 22:00", "2026-12-31 02:00", "confirmed"),
    (314, 2, "青禾科技, 行政部", "2026-12-31 00:30", "2026-12-31 02:00", "confirmed"),
    (315, 3, "星河传媒, 市场部", "2026-12-31 10:00", "2026-12-31 11:00", "confirmed"),
    (316, 4, "周予安（示例）", "2026-12-31 14:00", "2026-12-31 15:00", "confirmed"),
    (317, 1, "林知夏（示例）", "2026-12-31 09:00", "2026-12-31 09:30", "cancelled"),
    (318, 1, "陈一诺（示例）", "2027-01-01 00:30", "2027-01-01 02:00", "confirmed"),
]


def _to_utc_text(local_text: str) -> str:
    dt = datetime.strptime(local_text, "%Y-%m-%d %H:%M").replace(tzinfo=TZ).astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build(rows: list[tuple], created_hour: int) -> dict:
    created_base = datetime(2026, 12, 20, created_hour, 0, 0, tzinfo=UTC)
    bookings = []
    for offset, (booking_id, space_id, customer, start_local, end_local, status) in enumerate(rows):
        item = {
            "id": booking_id,
            "space_id": space_id,
            "customer_name": customer,
            "start_at": _to_utc_text(start_local),
            "end_at": _to_utc_text(end_local),
            "status": status,
            "created_at": (created_base + timedelta(minutes=offset * 5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "cancelled_at": None,
        }
        if status == "cancelled":
            item["cancelled_at"] = (created_base + timedelta(hours=5, minutes=offset)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        bookings.append(item)
    return {"spaces": [dict(s) for s in SPACES], "bookings": bookings}


def main() -> None:
    api = build(API_BOOKINGS, 3)
    e2e = build(E2E_BOOKINGS, 4)
    (DATA_DIR / "seed_api.json").write_text(
        json.dumps(api, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (DATA_DIR / "seed_e2e.json").write_text(
        json.dumps(e2e, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote seed_api.json ({len(api['bookings'])} bookings), seed_e2e.json ({len(e2e['bookings'])} bookings)")


if __name__ == "__main__":
    main()
