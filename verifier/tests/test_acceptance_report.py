"""验收维度：月结汇总（自然月边界、跨月拆段归属、取消排除、缓存一致性）。"""
from __future__ import annotations

import helpers


def test_december_2026_report_exact_totals(api_client):
    """2026-12：18 笔、1515 分钟、202039 分；按日与按空间明细核对。"""
    report = api_client.get("/api/reports/monthly", params={"month": "2026-12"}).json()
    assert report["month"] == "2026-12"
    assert report["timezone"] == "Asia/Shanghai"
    assert report["booking_count"] == 18
    assert report["total_minutes"] == 1515
    assert report["total_amount_cents"] == 202039
    assert report["by_day"] == [
        {"date": "2026-12-29", "booking_count": 7, "minutes": 510, "amount_cents": 77025},
        {"date": "2026-12-30", "booking_count": 6, "minutes": 513, "amount_cents": 77293},
        {"date": "2026-12-31", "booking_count": 7, "minutes": 492, "amount_cents": 47721},
    ]
    assert report["by_space"] == [
        {"space_id": 1, "space_name": "静音工位 A-01", "booking_count": 6, "minutes": 555, "amount_cents": 44863},
        {"space_id": 2, "space_name": "静音工位 A-02", "booking_count": 6, "minutes": 450, "amount_cents": 36376},
        {"space_id": 3, "space_name": "会议室·青竹（6 人）", "booking_count": 4, "minutes": 330, "amount_cents": 70400},
        {"space_id": 4, "space_name": "会议室·远山（12 人）", "booking_count": 2, "minutes": 180, "amount_cents": 50400},
    ]


def test_january_2027_report_attributes_cross_year_segments(api_client):
    """2027-01：5 笔、315 分钟、61288 分。

    - 2026-12-31 23:00→2027-01-01 01:00 的预约（104）只在 1 月计 60 分钟 / 12800；
    - 2026-12-31 23:45→2027-01-01 00:15（105）只在 1 月计 15 分钟 / 1213；
    - 2027-01-01 00:30（114，UTC 属 12-31）必须归入 1 月：90 分钟 / 7275；
    - 2027-01-01 10:00–12:00（117）：120 分钟 / 33600；2027-01-02 09:00–09:30（123）：30 分钟 / 6400。
    """
    report = api_client.get("/api/reports/monthly", params={"month": "2027-01"}).json()
    assert report["month"] == "2027-01"
    assert report["booking_count"] == 5
    assert report["total_minutes"] == 315
    assert report["total_amount_cents"] == 61288
    assert report["by_day"] == [
        {"date": "2027-01-01", "booking_count": 4, "minutes": 285, "amount_cents": 54888},
        {"date": "2027-01-02", "booking_count": 1, "minutes": 30, "amount_cents": 6400},
    ]
    assert report["by_space"] == [
        {"space_id": 1, "space_name": "静音工位 A-01", "booking_count": 2, "minutes": 105, "amount_cents": 8488},
        {"space_id": 3, "space_name": "会议室·青竹（6 人）", "booking_count": 2, "minutes": 90, "amount_cents": 19200},
        {"space_id": 4, "space_name": "会议室·远山（12 人）", "booking_count": 1, "minutes": 120, "amount_cents": 33600},
    ]


def test_empty_and_cancelled_only_months(api_client):
    """没有有效段的月份返回全 0 与空明细；已取消预约（120/121/122）不计入 12 月报表。"""
    for month in ("2026-11", "2027-02"):
        report = api_client.get("/api/reports/monthly", params={"month": month}).json()
        assert report["month"] == month
        assert report["booking_count"] == 0
        assert report["total_minutes"] == 0
        assert report["total_amount_cents"] == 0
        assert report["by_day"] == []
        assert report["by_space"] == []

    # 已取消预约的金额不得出现在任何月份：120（12-30 4850）、121（12-31 12800）、122（12-29 2425）
    dec = api_client.get("/api/reports/monthly", params={"month": "2026-12"}).json()
    dec_amount = dec["total_amount_cents"]
    # 若把取消的 120/121 计入，金额会多出 4850 / 12800；若把 122 计入会多出 2425
    for cancelled_amount in (4850, 12800, 2425):
        assert dec_amount not in (202039 + cancelled_amount,)


def test_report_internal_consistency(api_client):
    report = api_client.get("/api/reports/monthly", params={"month": "2026-12"}).json()
    assert sum(d["minutes"] for d in report["by_day"]) == report["total_minutes"]
    assert sum(d["amount_cents"] for d in report["by_day"]) == report["total_amount_cents"]
    assert sum(s["minutes"] for s in report["by_space"]) == report["total_minutes"]
    assert sum(s["amount_cents"] for s in report["by_space"]) == report["total_amount_cents"]
    # 每条预约只属于一个空间，因此空间笔数之和 = 当月不同预约数；按日笔数之和 ≥ 不同预约数（跨天重复计）
    assert sum(s["booking_count"] for s in report["by_space"]) == report["booking_count"]
    assert sum(d["booking_count"] for d in report["by_day"]) >= report["booking_count"]
    assert [d["date"] for d in report["by_day"]] == sorted(d["date"] for d in report["by_day"])
    assert [s["space_id"] for s in report["by_space"]] == sorted(s["space_id"] for s in report["by_space"])


def test_report_reflects_writes_immediately(api_client):
    """月结缓存必须随写入失效：新增 → 修改时间 → 取消，每次查询都要反映最新状态。"""
    month = "2027-09"
    empty = api_client.get("/api/reports/monthly", params={"month": month}).json()
    assert empty["booking_count"] == 0 and empty["total_amount_cents"] == 0

    created = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=3,
            customer_name="缓存验证（示例）",
            start="2027-09-10T10:00:00+08:00",
            end="2027-09-10T11:00:00+08:00",
        )
    )
    after_create = api_client.get("/api/reports/monthly", params={"month": month}).json()
    assert after_create["booking_count"] == 1
    assert after_create["total_minutes"] == 60
    assert after_create["total_amount_cents"] == 12800
    assert after_create["by_day"] == [
        {"date": "2027-09-10", "booking_count": 1, "minutes": 60, "amount_cents": 12800}
    ]

    patched = api_client.patch(
        f"/api/bookings/{created['id']}", json={"end_at": "2027-09-10T12:00:00+08:00"}
    )
    assert patched.status_code == 200, patched.text[:300]
    after_patch = api_client.get("/api/reports/monthly", params={"month": month}).json()
    assert after_patch["booking_count"] == 1
    assert after_patch["total_minutes"] == 120
    assert after_patch["total_amount_cents"] == 25600

    cancelled = api_client.post(f"/api/bookings/{created['id']}/cancel")
    assert cancelled.status_code == 200
    after_cancel = api_client.get("/api/reports/monthly", params={"month": month}).json()
    assert after_cancel["booking_count"] == 0
    assert after_cancel["total_minutes"] == 0
    assert after_cancel["total_amount_cents"] == 0
    assert after_cancel["by_day"] == []
    assert after_cancel["by_space"] == []
