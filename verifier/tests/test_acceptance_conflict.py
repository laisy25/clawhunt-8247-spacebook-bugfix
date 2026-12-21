"""验收维度：时段冲突（半开区间 / 包含与嵌套 / 取消不占位 / 修改排除自身 / 已取消不可改）。"""
from __future__ import annotations

import helpers


def _create(client, space_id, start, end, name="冲突测试（示例）"):
    return client.post(
        "/api/bookings",
        json={"space_id": space_id, "customer_name": name, "start_at": start, "end_at": end},
    )


def _assert_conflict(resp):
    assert resp.status_code == 409, f"期望 409，实际 {resp.status_code} {resp.text[:300]}"
    assert "SLOT_CONFLICT" in resp.text, f"响应体应含 SLOT_CONFLICT：{resp.text[:300]}"
    assert "冲突" in resp.text, f"响应体应包含可读的「冲突」提示：{resp.text[:300]}"


def test_nested_booking_is_rejected(api_client):
    """新预约完全落在已有预约内部（已有 10:00–14:00，新 11:00–12:00）必须 409。"""
    outer = helpers.assert_created(_create(api_client, 3, "2027-07-01T10:00:00+08:00", "2027-07-01T14:00:00+08:00"))
    _assert_conflict(_create(api_client, 3, "2027-07-01T11:00:00+08:00", "2027-07-01T12:00:00+08:00"))
    page = api_client.get("/api/bookings", params={"date": "2027-07-01", "page_size": 100}).json()
    assert helpers.ids_of(page) == [outer["id"]]


def test_containing_booking_is_rejected(api_client):
    """新预约完全包住已有预约（已有 10:00–12:00，新 09:00–13:00）必须 409。"""
    helpers.assert_created(_create(api_client, 3, "2027-07-02T10:00:00+08:00", "2027-07-02T12:00:00+08:00"))
    _assert_conflict(_create(api_client, 3, "2027-07-02T09:00:00+08:00", "2027-07-02T13:00:00+08:00"))


def test_adjacent_bookings_are_allowed(api_client):
    """半开区间：已有 10:00–12:00；09:00–10:00 与 12:00–13:00 均应与它首尾相接而不算冲突。"""
    existing = helpers.assert_created(_create(api_client, 3, "2027-07-03T10:00:00+08:00", "2027-07-03T12:00:00+08:00"))
    before = helpers.assert_created(_create(api_client, 3, "2027-07-03T09:00:00+08:00", "2027-07-03T10:00:00+08:00"))
    after = helpers.assert_created(_create(api_client, 3, "2027-07-03T12:00:00+08:00", "2027-07-03T13:00:00+08:00"))
    assert before["end_at"] == "2027-07-03T02:00:00Z"
    assert after["start_at"] == "2027-07-03T04:00:00Z"

    page = api_client.get("/api/bookings", params={"date": "2027-07-03", "page_size": 100}).json()
    assert helpers.ids_of(page) == [before["id"], existing["id"], after["id"]]


def test_cancelled_booking_does_not_block_the_slot(api_client):
    """已取消的预约不占用时段：取消后同一时段可再次预订。"""
    first = helpers.assert_created(_create(api_client, 4, "2027-07-04T10:00:00+08:00", "2027-07-04T11:00:00+08:00"))
    cancelled = api_client.post(f"/api/bookings/{first['id']}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"

    again = helpers.assert_created(_create(api_client, 4, "2027-07-04T10:00:00+08:00", "2027-07-04T11:00:00+08:00"))
    assert again["id"] != first["id"]
    # 新预约占位后，重叠请求仍应被拒绝
    _assert_conflict(_create(api_client, 4, "2027-07-04T10:30:00+08:00", "2027-07-04T11:30:00+08:00"))


def test_other_space_does_not_conflict(api_client):
    helpers.assert_created(_create(api_client, 1, "2027-07-05T10:00:00+08:00", "2027-07-05T11:00:00+08:00"))
    other = helpers.assert_created(_create(api_client, 2, "2027-07-05T10:00:00+08:00", "2027-07-05T11:00:00+08:00"))
    assert other["space_id"] == 2


def test_patch_excludes_self_and_checks_new_overlap(api_client):
    """PATCH 改时间：必须排除自身；改为与其它预约重叠时必须 409。"""
    first = helpers.assert_created(_create(api_client, 1, "2027-07-06T10:00:00+08:00", "2027-07-06T11:00:00+08:00"))

    # 仅把结束时间从 11:00 延到 12:00：不能因为与自己重叠而报 409
    extended = api_client.patch(f"/api/bookings/{first['id']}", json={"end_at": "2027-07-06T12:00:00+08:00"})
    assert extended.status_code == 200, f"PATCH 延长自身时段被误判冲突：{extended.status_code} {extended.text[:300]}"
    body = extended.json()
    assert body["start_at"] == "2027-07-06T02:00:00Z"
    assert body["end_at"] == "2027-07-06T04:00:00Z"
    assert body["duration_minutes"] == 120
    assert body["amount_cents"] == 9700

    second = helpers.assert_created(_create(api_client, 1, "2027-07-06T12:00:00+08:00", "2027-07-06T13:00:00+08:00"))
    # 把 second 往前挪到 11:00–13:00：与 first（10:00–12:00）重叠，必须 409
    bumped = api_client.patch(
        f"/api/bookings/{second['id']}",
        json={"start_at": "2027-07-06T11:00:00+08:00", "end_at": "2027-07-06T13:00:00+08:00"},
    )
    _assert_conflict(bumped)
    # 被拒绝后 second 保持原值
    unchanged = helpers.booking_by_id(api_client, second["id"])
    assert unchanged["start_at"] == "2027-07-06T04:00:00Z"
    assert unchanged["end_at"] == "2027-07-06T05:00:00Z"


def test_patch_allows_adjacent_but_rejects_overlap(api_client):
    a = helpers.assert_created(_create(api_client, 1, "2027-07-07T10:00:00+08:00", "2027-07-07T11:00:00+08:00"))
    b = helpers.assert_created(_create(api_client, 1, "2027-07-07T12:00:00+08:00", "2027-07-07T13:00:00+08:00"))

    # 把 B 挪到 11:00–12:00（与 A 首尾相接）：允许
    moved = api_client.patch(
        f"/api/bookings/{b['id']}",
        json={"start_at": "2027-07-07T11:00:00+08:00", "end_at": "2027-07-07T12:00:00+08:00"},
    )
    assert moved.status_code == 200, f"相邻时段 PATCH 应允许：{moved.status_code} {moved.text[:300]}"

    # 把 B 挪到 10:30–11:30（与 A 重叠）：必须 409；此时已有预约 A 的开始时间 10:00 不在新区间内
    overlapped = api_client.patch(
        f"/api/bookings/{b['id']}",
        json={"start_at": "2027-07-07T10:30:00+08:00", "end_at": "2027-07-07T11:30:00+08:00"},
    )
    _assert_conflict(overlapped)
    # 把 A 挪到 10:30–11:30（与 B 的 11:00–12:00 重叠）：必须 409
    _assert_conflict(
        api_client.patch(
            f"/api/bookings/{a['id']}",
            json={"start_at": "2027-07-07T10:30:00+08:00", "end_at": "2027-07-07T11:30:00+08:00"},
        )
    )


def test_patch_cancelled_booking_is_rejected(api_client):
    booking = helpers.assert_created(_create(api_client, 2, "2027-07-08T10:00:00+08:00", "2027-07-08T11:00:00+08:00"))
    assert api_client.post(f"/api/bookings/{booking['id']}/cancel").status_code == 200
    resp = api_client.patch(f"/api/bookings/{booking['id']}", json={"customer_name": "改名尝试（示例）"})
    assert resp.status_code == 409, f"已取消预约不可修改，期望 409，实际 {resp.status_code}"
    assert "BOOKING_CANCELLED" in resp.text
    unchanged = helpers.booking_by_id(api_client, booking["id"])
    assert unchanged["customer_name"] == "冲突测试（示例）"
    assert unchanged["status"] == "cancelled"
