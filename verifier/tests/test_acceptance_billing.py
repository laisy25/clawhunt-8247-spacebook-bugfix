"""验收维度：拆段计费与 half-up 舍入（整数分，不使用浮点/银行家舍入）。"""
from __future__ import annotations

import helpers

# seed_api 每条预约的 (duration_minutes, amount_cents)
EXPECTED_AMOUNTS = {
    101: (120, 9700),
    102: (240, 19400),  # 120+120 分两段
    103: (90, 7275),
    104: (120, 25600),  # 60+60 分两段
    105: (30, 2426),  # 15+15：每段 1212.5 → 1213，合计 2426（整笔 30 分钟为 2425）
    106: (120, 25600),
    107: (90, 7275),
    108: (60, 16800),
    109: (60, 4850),
    110: (120, 33600),
    111: (90, 19200),
    112: (60, 4850),
    113: (120, 9700),
    114: (90, 7275),
    115: (60, 12800),
    116: (60, 4850),
    117: (120, 33600),
    118: (60, 4850),
    119: (60, 4850),
    120: (60, 4850),  # 已取消仍按原始区间计算金额
    121: (60, 12800),
    122: (30, 2425),  # 30 分钟整段：145500/60 = 2425 整
    123: (30, 6400),
    124: (30, 2426),  # 3+27：243 + 2183 = 2426
}


def test_all_seed_booking_amounts(api_client):
    """seed 中每条预约的时长与金额（含跨零点拆段、半分钟进位、取消预约）。"""
    payload = api_client.get("/api/bookings", params={"page_size": 100}).json()
    actual = {item["id"]: (item["duration_minutes"], item["amount_cents"]) for item in payload["items"]}
    assert actual == EXPECTED_AMOUNTS


def test_half_up_rounding_not_bankers_or_float(api_client):
    """费率 4850 分/小时（80.8333… 分/分钟）：
    - 39 分钟 = 3152.5 → half-up 3153（银行家舍入为 3152）；
    - 75 分钟 = 6062.5 → half-up 6063（银行家舍入为 6062）。
    """
    first = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=1,
            customer_name="舍入验证 A（示例）",
            start="2027-03-15T10:00:00+08:00",
            end="2027-03-15T10:39:00+08:00",
        )
    )
    assert first["duration_minutes"] == 39
    assert first["amount_cents"] == 3153, f"39 分钟 half-up 应为 3153，实际 {first['amount_cents']}"

    second = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=2,
            customer_name="舍入验证 B（示例）",
            start="2027-03-17T10:00:00+08:00",
            end="2027-03-17T11:15:00+08:00",
        )
    )
    assert second["duration_minutes"] == 75
    assert second["amount_cents"] == 6063, f"75 分钟 half-up 应为 6063，实际 {second['amount_cents']}"


def test_segment_level_rounding_for_cross_midnight(api_client):
    """23:57–00:27（30 分钟）拆成 3 分钟 + 27 分钟：243 + 2183 = 2426；整笔 30 分钟为 2425。"""
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=2,
            customer_name="拆段验证（示例）",
            start="2027-03-16T23:57:00+08:00",
            end="2027-03-17T00:27:00+08:00",
        )
    )
    assert booking["duration_minutes"] == 30
    assert booking["amount_cents"] == 2426


def test_cross_month_booking_splits_amount_and_report_attribution(api_client):
    """跨月预约 2027-04-30 23:45 → 2027-05-01 00:15：金额 1213+1213=2426；4 月与 5 月各计 15 分钟 / 1213 分。"""
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=1,
            customer_name="跨月验证（示例）",
            start="2027-04-30T23:45:00+08:00",
            end="2027-05-01T00:15:00+08:00",
        )
    )
    assert booking["duration_minutes"] == 30
    assert booking["amount_cents"] == 2426

    april = api_client.get("/api/reports/monthly", params={"month": "2027-04"}).json()
    assert april["booking_count"] == 1
    assert april["total_minutes"] == 15
    assert april["total_amount_cents"] == 1213
    assert april["by_day"] == [
        {"date": "2027-04-30", "booking_count": 1, "minutes": 15, "amount_cents": 1213}
    ]

    may = api_client.get("/api/reports/monthly", params={"month": "2027-05"}).json()
    assert may["booking_count"] == 1
    assert may["total_minutes"] == 15
    assert may["total_amount_cents"] == 1213
    assert may["by_day"] == [
        {"date": "2027-05-01", "booking_count": 1, "minutes": 15, "amount_cents": 1213}
    ]


def test_same_day_long_booking_amount_and_report(api_client):
    """同日 210 分钟（16800 分/小时）：210×16800÷60 = 58800 分，全部归属 2027-06-20。"""
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=4,
            customer_name="长时段验证（示例）",
            start="2027-06-20T09:00:00+08:00",
            end="2027-06-20T12:30:00+08:00",
        )
    )
    assert booking["duration_minutes"] == 210
    assert booking["amount_cents"] == 58800

    june = api_client.get("/api/reports/monthly", params={"month": "2027-06"}).json()
    assert june["booking_count"] == 1
    assert june["total_minutes"] == 210
    assert june["total_amount_cents"] == 58800
    assert june["by_day"] == [
        {"date": "2027-06-20", "booking_count": 1, "minutes": 210, "amount_cents": 58800}
    ]
    assert june["by_space"] == [
        {
            "space_id": 4,
            "space_name": "会议室·远山（12 人）",
            "booking_count": 1,
            "minutes": 210,
            "amount_cents": 58800,
        }
    ]
