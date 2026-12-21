"""回归维度：既有基础功能（健康检查、空间、创建/修改/取消、幂等取消、静态页面、导出表头）。"""
from __future__ import annotations

import helpers


def test_health_and_spaces(api_client):
    assert api_client.get("/api/health").json() == {"status": "ok"}
    spaces = api_client.get("/api/spaces").json()["items"]
    assert [s["id"] for s in spaces] == [1, 2, 3, 4]
    assert spaces[0]["name"] == "静音工位 A-01"
    assert spaces[0]["hourly_rate_cents"] == 4850
    assert spaces[3]["hourly_rate_cents"] == 16800


def test_create_get_patch_name_cancel_and_idempotent_cancel(api_client):
    booking = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=4,
            customer_name="回归测试（示例）",
            start="2028-01-05T10:00:00+08:00",
            end="2028-01-05T11:00:00+08:00",
        )
    )
    assert booking["status"] == "confirmed"
    assert booking["duration_minutes"] == 60
    assert booking["amount_cents"] == 16800
    assert booking["space_name"] == "会议室·远山（12 人）"

    fetched = helpers.booking_by_id(api_client, booking["id"])
    assert fetched["customer_name"] == "回归测试（示例）"

    # 只改客户名称：时间不变、不触发冲突检查
    renamed = api_client.patch(f"/api/bookings/{booking['id']}", json={"customer_name": "回归改名（示例）"})
    assert renamed.status_code == 200, renamed.text[:300]
    body = renamed.json()
    assert body["customer_name"] == "回归改名（示例）"
    assert body["start_at"] == booking["start_at"]
    assert body["end_at"] == booking["end_at"]
    assert body["amount_cents"] == 16800

    first_cancel = api_client.post(f"/api/bookings/{booking['id']}/cancel")
    assert first_cancel.status_code == 200
    cancelled = first_cancel.json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["cancelled_at"]
    assert cancelled["amount_cents"] == 16800  # 已取消仍返回原始区间金额

    second_cancel = api_client.post(f"/api/bookings/{booking['id']}/cancel")
    assert second_cancel.status_code == 200
    assert second_cancel.json()["status"] == "cancelled"
    assert second_cancel.json()["cancelled_at"] == cancelled["cancelled_at"]


def test_status_filter_without_date(api_client):
    """不带日期筛选时，status 过滤与默认包含已取消预约的行为保持正常。"""
    created = helpers.assert_created(
        helpers.create_booking(
            api_client,
            space_id=3,
            customer_name="状态过滤（示例）",
            start="2028-01-06T10:00:00+08:00",
            end="2028-01-06T11:00:00+08:00",
        )
    )
    assert api_client.post(f"/api/bookings/{created['id']}/cancel").status_code == 200

    confirmed = api_client.get("/api/bookings", params={"status": "confirmed", "page_size": 100}).json()
    cancelled = api_client.get("/api/bookings", params={"status": "cancelled", "page_size": 100}).json()
    all_rows = api_client.get("/api/bookings", params={"page_size": 100}).json()

    assert created["id"] in helpers.ids_of(cancelled)
    assert created["id"] not in helpers.ids_of(confirmed)
    assert created["id"] in helpers.ids_of(all_rows)
    assert all(item["status"] == "confirmed" for item in confirmed["items"])
    assert all(item["status"] == "cancelled" for item in cancelled["items"])
    # seed 的 3 条取消预约 + 新建的 1 条
    assert {122, 120, 121, created["id"]} <= set(helpers.ids_of(cancelled))


def test_static_frontend_and_export_header(api_client):
    index = api_client.get("/")
    assert index.status_code == 200
    assert "预约与结算台" in index.text
    assert 'data-testid="booking-table"' in index.text
    assert 'data-testid="report-month"' in index.text

    export = api_client.get("/api/export/bookings.csv")
    assert export.status_code == 200
    header = export.text.lstrip("\ufeff").splitlines()[0]
    assert header == "id,space_id,space_name,customer_name,start_local,end_local,duration_minutes,amount_cents,status"
