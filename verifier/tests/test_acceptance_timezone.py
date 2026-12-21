"""验收维度：时区与自然日归属（date 筛选按运营时区 UTC+8 的自然日交集语义）。"""
from __future__ import annotations

import helpers


def test_date_filter_matches_business_local_day_not_utc(api_client):
    """date=YYYY-MM-DD 按运营时区自然日「有交集」筛选，而不是按 UTC 开始日期。

    关键样例：
    - 2026-12-31 00:30（UTC 12-30 16:30）必须出现在 12-31，而不是 12-30；
    - 2026-12-30 22:00→12-31 02:00 的跨零点预约同时出现在 12-30 与 12-31；
    - 2027-01-01 00:30（UTC 12-31 16:30）只属于 01-01；
    - 2026-12-31 23:00→2027-01-01 01:00 的跨月预约同时出现在 12-31 与 01-01。
    """
    cases = {
        "2026-12-29": [108, 122, 106, 119, 118, 115, 107, 109],
        "2026-12-30": [101, 116, 111, 110, 120, 102, 124],
        "2026-12-31": [102, 124, 103, 112, 113, 121, 104, 105],
        "2027-01-01": [104, 105, 114, 117],
        "2027-01-02": [123],
    }
    for date_text, expected_ids in cases.items():
        payload = api_client.get("/api/bookings", params={"date": date_text, "page_size": 100}).json()
        assert helpers.ids_of(payload) == expected_ids, (
            f"date={date_text}: 期望 {expected_ids}，实际 {helpers.ids_of(payload)}"
        )
        assert payload["total"] == len(expected_ids)
        assert payload["pages"] == 1

    # 不属于 12-31 的预约不应出现（例如 12-30 白天的预约、2027-01-02 的预约）
    payload = api_client.get("/api/bookings", params={"date": "2026-12-31", "page_size": 100}).json()
    ids = set(helpers.ids_of(payload))
    assert 101 not in ids and 110 not in ids and 123 not in ids and 114 not in ids


def test_offset_inputs_are_normalized_to_same_instant(api_client):
    """+08:00 与 Z 表示同一绝对时刻：入库 / 返回 / 筛选都按绝对时刻处理。"""
    resp = helpers.create_booking(
        api_client,
        space_id=4,
        customer_name="时区验证（示例）",
        start="2027-03-01T10:00:00+08:00",
        end="2027-03-01T11:30:00+08:00",
    )
    booking = helpers.assert_created(resp)
    assert booking["start_at"] == "2027-03-01T02:00:00Z", booking["start_at"]
    assert booking["end_at"] == "2027-03-01T03:30:00Z", booking["end_at"]
    assert booking["duration_minutes"] == 90
    assert booking["amount_cents"] == 25200

    # 用 Z 传同一时刻，结果必须一致
    resp = helpers.create_booking(
        api_client,
        space_id=4,
        customer_name="时区验证 Z（示例）",
        start="2027-03-02T02:00:00Z",
        end="2027-03-02T03:30:00Z",
    )
    booking_z = helpers.assert_created(resp)
    assert booking_z["start_at"] == "2027-03-02T02:00:00Z"
    assert booking_z["duration_minutes"] == 90
    assert booking_z["amount_cents"] == 25200

    # 按运营时区自然日筛选：2027-03-01 属于 03-01，不属于 02-28；03-02 同理
    march1 = api_client.get("/api/bookings", params={"date": "2027-03-01", "page_size": 100}).json()
    assert booking["id"] in helpers.ids_of(march1)
    feb28 = api_client.get("/api/bookings", params={"date": "2027-02-28", "page_size": 100}).json()
    assert booking["id"] not in helpers.ids_of(feb28)
    march2 = api_client.get("/api/bookings", params={"date": "2027-03-02", "page_size": 100}).json()
    assert booking_z["id"] in helpers.ids_of(march2)


def test_cross_midnight_booking_belongs_to_both_local_days(api_client):
    """跨零点预约 [22:00, 次日 01:00) 同时出现在两天的筛选中，且不越界到相邻日期。"""
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=4,
            customer_name="跨天验证（示例）",
            start="2027-03-05T22:00:00+08:00",
            end="2027-03-06T01:00:00+08:00",
        )
    )
    for date_text, should_hit in [
        ("2027-03-05", True),
        ("2027-03-06", True),
        ("2027-03-04", False),
        ("2027-03-07", False),
    ]:
        payload = api_client.get("/api/bookings", params={"date": date_text, "page_size": 100}).json()
        assert (booking["id"] in helpers.ids_of(payload)) is should_hit, (
            f"date={date_text}: 期望命中={should_hit}"
        )


def test_early_morning_local_booking_is_not_attributed_to_previous_utc_day(api_client):
    """运营时区 2027-03-10 00:30（UTC 03-09 16:30）只属于 03-10，不属于 03-09。"""
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=3,
            customer_name="凌晨验证（示例）",
            start="2027-03-10T00:30:00+08:00",
            end="2027-03-10T01:30:00+08:00",
        )
    )
    assert booking["start_at"] == "2027-03-09T16:30:00Z"
    hit = api_client.get("/api/bookings", params={"date": "2027-03-10", "page_size": 100}).json()
    assert booking["id"] in helpers.ids_of(hit)
    miss = api_client.get("/api/bookings", params={"date": "2027-03-09", "page_size": 100}).json()
    assert booking["id"] not in helpers.ids_of(miss)
