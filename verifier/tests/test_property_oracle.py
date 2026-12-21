"""正确性属性：用独立 Oracle（oracle.py）对随机化 fixture 的列表 / 月结 / 导出 / 金额逐项对照。

fixture 由 verifier/data/generators.py 在运行时生成（与 workspace 的 data/seed.json 完全不同），
覆盖跨月、跨零点、月首凌晨、半分钟进位、取消预约、同开始时间并列、含逗号/引号客户名等。
"""
from __future__ import annotations

import csv
import io

import helpers
import oracle

ROW_KEYS = [
    "id",
    "space_id",
    "space_name",
    "customer_name",
    "start_at",
    "end_at",
    "status",
    "duration_minutes",
    "amount_cents",
]


def test_all_booking_rows_match_oracle(property_client, property_seed_data):
    spaces = property_seed_data["spaces"]
    bookings = property_seed_data["bookings"]
    got = helpers.all_items(property_client)
    expected = oracle.expected_list(spaces, bookings, page_size=100)["items"]
    assert len(got) == len(expected) == len(bookings)
    got_by_id = {row["id"]: row for row in got}
    for exp in expected:
        row = got_by_id[exp["id"]]
        for key in ROW_KEYS:
            assert row[key] == exp[key], f"id={exp['id']} 字段 {key}: 实际 {row[key]!r}，期望 {exp[key]!r}"


def test_list_filters_and_pagination_match_oracle(property_client, property_seed_data):
    spaces = property_seed_data["spaces"]
    bookings = property_seed_data["bookings"]

    cases = []
    for date_text in [None, "2026-12-01", "2026-12-15", "2026-12-30", "2026-12-31", "2027-01-01", "2027-01-31", "2027-02-01"]:
        cases.append(dict(date_text=date_text, status=None, space_id=None, page=1, page_size=10))
    cases += [
        dict(date_text="2026-12-31", status="confirmed", space_id=None, page=1, page_size=100),
        dict(date_text=None, status="cancelled", space_id=None, page=1, page_size=100),
        dict(date_text="2026-12-30", status=None, space_id=1, page=1, page_size=5),
        dict(date_text="2026-12-30", status=None, space_id=1, page=2, page_size=5),
        dict(date_text="2027-01-01", status=None, space_id=None, page=2, page_size=3),
        dict(date_text="2026-12-01", status="confirmed", space_id=4, page=1, page_size=10),
        dict(date_text=None, status=None, space_id=2, page=3, page_size=2),
        dict(date_text=None, status=None, space_id=None, page=6, page_size=10),
    ]

    for case in cases:
        expected = oracle.expected_list(spaces, bookings, **case)
        params = {"page": case["page"], "page_size": case["page_size"]}
        if case["date_text"]:
            params["date"] = case["date_text"]
        if case["status"]:
            params["status"] = case["status"]
        if case["space_id"]:
            params["space_id"] = case["space_id"]
        got = property_client.get("/api/bookings", params=params).json()
        label = f"case={case}"
        assert got["total"] == expected["total"], f"{label} total: {got['total']} != {expected['total']}"
        assert got["pages"] == expected["pages"], f"{label} pages: {got['pages']} != {expected['pages']}"
        assert got["page"] == expected["page"]
        assert helpers.ids_of(got) == helpers.ids_of(expected), f"{label} ids 不一致"
        for got_row, exp_row in zip(got["items"], expected["items"]):
            for key in ROW_KEYS:
                assert got_row[key] == exp_row[key], f"{label} id={exp_row['id']} {key} 不一致"


def test_report_matches_oracle_for_months(property_client, property_seed_data):
    spaces = property_seed_data["spaces"]
    bookings = property_seed_data["bookings"]
    for month in ["2026-11", "2026-12", "2027-01", "2027-02", "2027-03"]:
        expected = oracle.expected_report(spaces, bookings, month)
        got = property_client.get("/api/reports/monthly", params={"month": month}).json()
        assert got == expected, f"month={month} 报表与 oracle 不一致"


def test_export_matches_oracle(property_client, property_seed_data):
    spaces = property_seed_data["spaces"]
    bookings = property_seed_data["bookings"]
    cases = [
        dict(date_text=None, status=None, space_id=None),
        dict(date_text="2026-12-31", status=None, space_id=None),
        dict(date_text="2027-01-01", status=None, space_id=None),
        dict(date_text=None, status="cancelled", space_id=None),
        dict(date_text="2026-12-30", status="confirmed", space_id=None),
        dict(date_text=None, status=None, space_id=2),
        dict(date_text="2026-12-01", status=None, space_id=None),
    ]
    for case in cases:
        expected = oracle.expected_export(spaces, bookings, **case)
        params = {}
        if case["date_text"]:
            params["date"] = case["date_text"]
        if case["status"]:
            params["status"] = case["status"]
        if case["space_id"]:
            params["space_id"] = case["space_id"]
        resp = property_client.get("/api/export/bookings.csv", params=params)
        assert resp.status_code == 200
        reader = csv.DictReader(io.StringIO(resp.text.lstrip("\ufeff")))
        rows = list(reader)
        assert list(reader.fieldnames or []) == oracle.export_columns
        assert rows == expected, f"export case={case} 与 oracle 不一致"


def test_dynamic_writes_match_oracle_and_month_attribution(property_mutation_client, property_seed_data):
    """动态新建（+08:00 与 Z 输入、跨零点、跨 UTC 日期）后的列表 / 月结 / 导出与 oracle 一致。"""
    client = property_mutation_client
    spaces = [dict(s) for s in property_seed_data["spaces"]]
    bookings = [dict(b) for b in property_seed_data["bookings"]]

    first = helpers.assert_created(
        helpers.create_booking(
            client,
            space_id=3,
            customer_name="动态验证（示例）",
            start="2027-06-01T22:00:00+08:00",
            end="2027-06-02T02:00:00+08:00",
        )
    )
    assert first["start_at"] == "2027-06-01T14:00:00Z"
    assert first["end_at"] == "2027-06-01T18:00:00Z"
    assert first["duration_minutes"] == 240
    assert first["amount_cents"] == 51200
    bookings.append(
        {
            "id": first["id"],
            "space_id": 3,
            "customer_name": "动态验证（示例）",
            "start_at": first["start_at"],
            "end_at": first["end_at"],
            "status": "confirmed",
        }
    )

    second = helpers.assert_created(
        helpers.create_booking(
            client,
            space_id=4,
            customer_name="动态验证 Z（示例）",
            start="2027-06-03T16:30:00Z",
            end="2027-06-03T18:00:00Z",
        )
    )
    assert second["start_at"] == "2027-06-03T16:30:00Z"
    assert second["duration_minutes"] == 90
    assert second["amount_cents"] == 25200
    bookings.append(
        {
            "id": second["id"],
            "space_id": 4,
            "customer_name": "动态验证 Z（示例）",
            "start_at": second["start_at"],
            "end_at": second["end_at"],
            "status": "confirmed",
        }
    )

    for date_text, expected_ids in [
        ("2027-06-01", [first["id"]]),
        ("2027-06-02", [first["id"]]),
        ("2027-06-03", []),
        ("2027-06-04", [second["id"]]),
    ]:
        payload = client.get("/api/bookings", params={"date": date_text, "page_size": 100}).json()
        assert payload["total"] == len(expected_ids), f"date={date_text} total"
        assert helpers.ids_of(payload) == expected_ids, f"date={date_text} ids"

    expected_report = oracle.expected_report(spaces, bookings, "2027-06")
    assert client.get("/api/reports/monthly", params={"month": "2027-06"}).json() == expected_report

    expected_export = oracle.expected_export(spaces, bookings, date_text="2027-06-01")
    resp = client.get("/api/export/bookings.csv", params={"date": "2027-06-01"})
    rows = list(csv.DictReader(io.StringIO(resp.text.lstrip("\ufeff"))))
    assert rows == expected_export
