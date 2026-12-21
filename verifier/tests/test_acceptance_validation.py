"""验收维度：入参校验与错误码（422 / 404 / 409）。"""
from __future__ import annotations

import helpers


def _post(client, payload):
    return client.post("/api/bookings", json=payload)


def _valid_payload(**overrides):
    payload = {
        "space_id": 4,
        "customer_name": "校验测试（示例）",
        "start_at": "2027-12-01T10:00:00+08:00",
        "end_at": "2027-12-01T10:30:00+08:00",
    }
    payload.update(overrides)
    return payload


def test_naive_and_badly_formatted_datetimes_are_rejected(api_client):
    """不带时区偏移、秒不为 0、无法解析的时间一律 422。"""
    naive_start = _post(api_client, _valid_payload(start_at="2027-12-01T10:00:00"))
    assert naive_start.status_code == 422, f"naive start 应 422，实际 {naive_start.status_code} {naive_start.text[:200]}"

    naive_end = _post(api_client, _valid_payload(end_at="2027-12-01T10:30:00"))
    assert naive_end.status_code == 422

    with_seconds = _post(
        api_client,
        _valid_payload(start_at="2027-12-01T10:00:30+08:00", end_at="2027-12-01T10:31:00+08:00"),
    )
    assert with_seconds.status_code == 422, f"秒不为 0 应 422，实际 {with_seconds.status_code}"

    garbage = _post(api_client, _valid_payload(start_at="not-a-time"))
    assert garbage.status_code == 422


def test_duration_bounds_are_enforced(api_client):
    """时长必须满足 30 ≤ 分钟数 ≤ 10080，且结束晚于开始。"""
    # 少于 30 分钟（29 分钟）
    short = _post(
        api_client,
        _valid_payload(start_at="2027-12-01T10:00:00+08:00", end_at="2027-12-01T10:29:00+08:00"),
    )
    assert short.status_code == 422, f"29 分钟应 422，实际 {short.status_code} {short.text[:200]}"

    # 恰好 30 分钟：允许
    exactly_30 = _post(api_client, _valid_payload())
    assert exactly_30.status_code == 201, exactly_30.text[:300]
    assert exactly_30.json()["duration_minutes"] == 30

    # 超过 7 天（10081 分钟）
    too_long = _post(
        api_client,
        _valid_payload(
            space_id=1,
            start_at="2027-12-01T00:00:00+08:00",
            end_at="2027-12-08T00:01:00+08:00",
        ),
    )
    assert too_long.status_code == 422, f"10081 分钟应 422，实际 {too_long.status_code} {too_long.text[:200]}"

    # 恰好 7 天（10080 分钟）：允许
    exactly_7d = _post(
        api_client,
        _valid_payload(
            space_id=2,
            start_at="2027-12-10T00:00:00+08:00",
            end_at="2027-12-17T00:00:00+08:00",
        ),
    )
    assert exactly_7d.status_code == 201, exactly_7d.text[:300]
    assert exactly_7d.json()["duration_minutes"] == 10080

    # 结束等于 / 早于开始
    equal = _post(
        api_client,
        _valid_payload(start_at="2027-12-02T10:00:00+08:00", end_at="2027-12-02T10:00:00+08:00"),
    )
    assert equal.status_code == 422
    reversed_ = _post(
        api_client,
        _valid_payload(start_at="2027-12-02T11:00:00+08:00", end_at="2027-12-02T10:00:00+08:00"),
    )
    assert reversed_.status_code == 422


def test_customer_name_validation_and_trim(api_client):
    blank = _post(api_client, _valid_payload(customer_name="   "))
    assert blank.status_code == 422, f"空白客户名应 422，实际 {blank.status_code}"

    too_long = _post(api_client, _valid_payload(customer_name="客" * 41))
    assert too_long.status_code == 422, f"41 字客户名应 422，实际 {too_long.status_code}"

    exactly_40 = _post(
        api_client,
        _valid_payload(
            space_id=4,
            start_at="2027-12-04T10:00:00+08:00",
            end_at="2027-12-04T10:30:00+08:00",
            customer_name="客" * 40,
        ),
    )
    assert exactly_40.status_code == 201, exactly_40.text[:300]
    assert exactly_40.json()["customer_name"] == "客" * 40

    trimmed = _post(
        api_client,
        _valid_payload(
            space_id=3,
            start_at="2027-12-03T10:00:00+08:00",
            end_at="2027-12-03T10:30:00+08:00",
            customer_name="  张三（示例）  ",
        ),
    )
    assert trimmed.status_code == 201
    assert trimmed.json()["customer_name"] == "张三（示例）"


def test_unknown_resources_return_404(api_client):
    resp = _post(api_client, _valid_payload(space_id=999))
    assert resp.status_code == 404, f"未知空间应 404，实际 {resp.status_code} {resp.text[:200]}"
    assert "SPACE_NOT_FOUND" in resp.text

    assert api_client.get("/api/bookings/999999").status_code == 404
    assert api_client.patch("/api/bookings/999999", json={"customer_name": "x"}).status_code == 404
    assert api_client.post("/api/bookings/999999/cancel").status_code == 404


def test_invalid_query_parameters_return_422(api_client):
    assert api_client.get("/api/bookings", params={"date": "2026-13-40"}).status_code == 422
    assert api_client.get("/api/bookings", params={"status": "bogus"}).status_code == 422
    assert api_client.get("/api/bookings", params={"page": 0}).status_code == 422
    assert api_client.get("/api/bookings", params={"page_size": 0}).status_code == 422
    assert api_client.get("/api/bookings", params={"page_size": 101}).status_code == 422
    assert api_client.get("/api/reports/monthly", params={"month": "2026-13"}).status_code == 422
    assert api_client.get("/api/reports/monthly", params={"month": "2026/12"}).status_code == 422
    assert api_client.get("/api/reports/monthly").status_code == 422
