"""现有基础用例：覆盖健康检查、空间、基础创建/取消、重叠拒绝、列表、同日结算与导出表头。

说明：这些用例只覆盖最常见的主路径，且当前全部通过；它们不是完整验收（完整验收见交付包的 verifier）。
"""
from __future__ import annotations


def _create(client, *, space_id=1, name="测试客户", start="2027-03-01T10:00:00+08:00", end="2027-03-01T11:00:00+08:00"):
    return client.post(
        "/api/bookings",
        json={"space_id": space_id, "customer_name": name, "start_at": start, "end_at": end},
    )


def test_health_and_spaces(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    spaces = client.get("/api/spaces").json()["items"]
    assert [s["id"] for s in spaces] == [1, 2, 3, 4]
    assert spaces[0]["hourly_rate_cents"] == 4850


def test_create_get_and_cancel_booking(client):
    resp = _create(client, space_id=1, start="2027-03-01T10:00:00+08:00", end="2027-03-01T11:00:00+08:00")
    assert resp.status_code == 201
    booking = resp.json()
    assert booking["status"] == "confirmed"
    assert booking["duration_minutes"] == 60
    assert booking["amount_cents"] == 4850

    fetched = client.get(f"/api/bookings/{booking['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == booking["id"]

    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    # 取消幂等
    again = client.post(f"/api/bookings/{booking['id']}/cancel")
    assert again.status_code == 200
    assert again.json()["status"] == "cancelled"


def test_overlapping_booking_is_rejected(client):
    first = _create(client, space_id=1, start="2027-03-02T10:00:00+08:00", end="2027-03-02T11:00:00+08:00")
    assert first.status_code == 201
    # 新预约与已有预约在开头部分重叠（已有预约 10:00 开始，落在新预约 09:30–10:30 内）
    second = _create(client, space_id=1, start="2027-03-02T09:30:00+08:00", end="2027-03-02T10:30:00+08:00")
    assert second.status_code == 409
    assert "SLOT_CONFLICT" in second.text


def test_list_returns_created_bookings_for_a_date(client):
    a = _create(client, space_id=1, start="2027-03-03T10:00:00+08:00", end="2027-03-03T11:00:00+08:00")
    b = _create(client, space_id=2, start="2027-03-03T14:00:00+08:00", end="2027-03-03T15:00:00+08:00")
    assert a.status_code == 201 and b.status_code == 201
    payload = client.get("/api/bookings", params={"date": "2027-03-03"}).json()
    assert payload["total"] == 2
    assert {item["id"] for item in payload["items"]} == {a.json()["id"], b.json()["id"]}


def test_same_day_report_totals(client):
    created = _create(
        client,
        space_id=3,
        name="星澜设计工作室",
        start="2027-03-04T10:00:00+08:00",
        end="2027-03-04T11:30:00+08:00",
    )
    assert created.status_code == 201
    report = client.get("/api/reports/monthly", params={"month": "2027-03"}).json()
    assert report["month"] == "2027-03"
    assert report["timezone"] == "Asia/Shanghai"
    assert report["booking_count"] == 1
    assert report["total_minutes"] == 90
    assert report["total_amount_cents"] == 19200
    assert [d["date"] for d in report["by_day"]] == ["2027-03-04"]


def test_export_has_expected_header(client):
    resp = client.get("/api/export/bookings.csv")
    assert resp.status_code == 200
    first_line = resp.text.splitlines()[0]
    assert first_line == "id,space_id,space_name,customer_name,start_local,end_local,duration_minutes,amount_cents,status"
