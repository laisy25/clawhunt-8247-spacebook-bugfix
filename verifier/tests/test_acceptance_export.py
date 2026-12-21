"""验收维度：CSV 导出（本地时间、筛选语义、排序、全量导出、标准 CSV 转义）。"""
from __future__ import annotations

import csv
import io

import oracle
from conftest import load_seed

EXPECTED_COLUMNS = oracle.export_columns


def _parse_csv(text: str) -> tuple[list[str], list[dict]]:
    body = text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(body))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def test_full_export_matches_oracle_and_is_not_truncated(api_client):
    seed = load_seed("seed_api.json")
    expected = oracle.expected_export(seed["spaces"], seed["bookings"])
    resp = api_client.get("/api/export/bookings.csv")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    columns, rows = _parse_csv(resp.text)
    assert columns == EXPECTED_COLUMNS
    assert len(rows) == 24, f"导出应包含全部 24 条（不能被分页截断），实际 {len(rows)}"
    assert rows == expected

    by_id = {row["id"]: row for row in rows}
    # 本地时间按 UTC+8 输出
    assert by_id["102"]["start_local"] == "2026-12-30 22:00"
    assert by_id["102"]["end_local"] == "2026-12-31 02:00"
    assert by_id["102"]["amount_cents"] == "19400"
    assert by_id["103"]["start_local"] == "2026-12-31 00:30"
    assert by_id["104"]["end_local"] == "2027-01-01 01:00"
    assert by_id["105"]["start_local"] == "2026-12-31 23:45"
    assert by_id["105"]["end_local"] == "2027-01-01 00:15"
    assert by_id["105"]["amount_cents"] == "2426"
    assert by_id["114"]["start_local"] == "2027-01-01 00:30"
    assert by_id["124"]["start_local"] == "2026-12-30 23:57"
    assert by_id["124"]["end_local"] == "2026-12-31 00:27"
    assert by_id["120"]["status"] == "cancelled"


def test_export_date_filter_uses_overlap_semantics(api_client):
    """导出与列表共用筛选语义：date=2026-12-31 命中 8 条（含跨零点/凌晨/取消），按 (start_at, id) 排序。"""
    seed = load_seed("seed_api.json")
    expected = oracle.expected_export(seed["spaces"], seed["bookings"], date_text="2026-12-31")
    resp = api_client.get("/api/export/bookings.csv", params={"date": "2026-12-31"})
    assert resp.status_code == 200
    _, rows = _parse_csv(resp.text)
    assert [row["id"] for row in rows] == ["102", "124", "103", "112", "113", "121", "104", "105"]
    assert rows == expected

    # 2026-12-30 的导出应含 101/116/111/110/120/102/124，而不含 12-31 凌晨的 103
    resp30 = api_client.get("/api/export/bookings.csv", params={"date": "2026-12-30"})
    _, rows30 = _parse_csv(resp30.text)
    assert [row["id"] for row in rows30] == ["101", "116", "111", "110", "120", "102", "124"]


def test_export_status_and_space_filters(api_client):
    seed = load_seed("seed_api.json")
    spaces = seed["spaces"]
    bookings = seed["bookings"]

    cancelled = api_client.get("/api/export/bookings.csv", params={"status": "cancelled"})
    _, rows = _parse_csv(cancelled.text)
    assert rows == oracle.expected_export(spaces, bookings, status="cancelled")
    assert [row["id"] for row in rows] == ["122", "120", "121"]

    confirmed_dec31 = api_client.get(
        "/api/export/bookings.csv", params={"date": "2026-12-31", "status": "confirmed"}
    )
    _, rows = _parse_csv(confirmed_dec31.text)
    assert [row["id"] for row in rows] == ["102", "124", "103", "112", "113", "104", "105"]

    space3 = api_client.get("/api/export/bookings.csv", params={"space_id": 3})
    _, rows = _parse_csv(space3.text)
    assert rows == oracle.expected_export(spaces, bookings, space_id=3)
    assert [row["id"] for row in rows] == ["106", "115", "111", "121", "104", "123"]


def test_csv_quoting_roundtrips_special_customer_names(api_client):
    """客户名含逗号 / 双引号时，必须按 RFC 4180 转义，解析后还原原值且列不错位。"""
    resp = api_client.get("/api/export/bookings.csv")
    _, rows = _parse_csv(resp.text)
    assert all(None not in row for row in rows), "存在多余列（CSV 转义错误）"
    assert all(row["space_name"] and row["status"] for row in rows)

    by_id = {row["id"]: row for row in rows}
    assert by_id["103"]["customer_name"] == "青禾科技, 行政部"
    assert by_id["108"]["customer_name"] == "星河传媒, 市场部"
    assert by_id["109"]["customer_name"] == '青禾"工作室"'
    # 含逗号的行必须含 9 列而非 10 列
    raw_lines = [line for line in resp.text.lstrip("\ufeff").splitlines() if line.startswith("103,")]
    assert len(raw_lines) == 1
    assert '"青禾科技, 行政部"' in raw_lines[0]
