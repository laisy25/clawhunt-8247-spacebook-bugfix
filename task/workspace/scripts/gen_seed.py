"""生成演示用初始数据 data/seed.json。

全部空间、客户名称与预约均为虚构示例，不含任何真实生产数据、个人信息或凭证。
时间以运营时区（UTC+08:00）书写，落盘时转换为 UTC 文本（YYYY-MM-DDTHH:MM:SSZ）。

用法：
    python scripts/gen_seed.py
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
UTC = timezone.utc
BASE_DIR = Path(__file__).resolve().parent.parent

SPACES = [
    {"id": 1, "name": "静音工位 A-01", "hourly_rate_cents": 4850},
    {"id": 2, "name": "静音工位 A-02", "hourly_rate_cents": 4850},
    {"id": 3, "name": "会议室·青竹（6 人）", "hourly_rate_cents": 12800},
    {"id": 4, "name": "会议室·远山（12 人）", "hourly_rate_cents": 16800},
]

# (id, space_id, customer_name, 本地开始, 本地结束, 状态)
BOOKINGS = [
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


def to_utc_text(local_text: str) -> str:
    dt = datetime.strptime(local_text, "%Y-%m-%d %H:%M").replace(tzinfo=TZ).astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def build_seed() -> dict:
    created_base = datetime(2026, 12, 20, 3, 0, 0, tzinfo=UTC)
    bookings = []
    for offset, (booking_id, space_id, customer, start_local, end_local, status) in enumerate(BOOKINGS):
        created_at = (created_base + timedelta(minutes=offset * 7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        item = {
            "id": booking_id,
            "space_id": space_id,
            "customer_name": customer,
            "start_at": to_utc_text(start_local),
            "end_at": to_utc_text(end_local),
            "status": status,
            "created_at": created_at,
            "cancelled_at": None,
        }
        if status == "cancelled":
            item["cancelled_at"] = (created_base + timedelta(hours=6, minutes=offset)).strftime("%Y-%m-%dT%H:%M:%SZ")
        bookings.append(item)
    return {"spaces": SPACES, "bookings": bookings}


def main() -> None:
    payload = build_seed()
    out = BASE_DIR / "data" / "seed.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(payload['spaces'])} spaces, {len(payload['bookings'])} bookings)")


if __name__ == "__main__":
    main()
