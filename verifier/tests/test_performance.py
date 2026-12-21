"""性能预算：3000 条预约规模下，月结 / 导出 / 列表筛选的耗时上限与结果正确性。

阈值按参考解在本机实测（约 0.05–0.3s）留出约 10 倍余量；同时校验结果与 oracle 一致，
防止「返回空结果/缓存假数据」式的伪优化通过。
"""
from __future__ import annotations

import csv
import io
import time

import helpers
import oracle

REPORT_COLD_BUDGET_S = 3.0
REPORT_WARM_BUDGET_S = 1.5
EXPORT_BUDGET_S = 3.0
LIST_BUDGET_S = 1.5


def test_report_export_list_within_budget_and_correct(perf_client, perf_seed_data):
    spaces = perf_seed_data["spaces"]
    bookings = perf_seed_data["bookings"]
    assert len(bookings) == 3000

    started = time.perf_counter()
    report = perf_client.get("/api/reports/monthly", params={"month": "2026-12"}).json()
    report_cold_s = time.perf_counter() - started

    started = time.perf_counter()
    report_again = perf_client.get("/api/reports/monthly", params={"month": "2026-12"}).json()
    report_warm_s = time.perf_counter() - started

    started = time.perf_counter()
    export_resp = perf_client.get("/api/export/bookings.csv", params={"date": "2026-12-15"})
    export_s = time.perf_counter() - started

    started = time.perf_counter()
    listing = perf_client.get(
        "/api/bookings", params={"date": "2026-12-15", "page": 1, "page_size": 10}
    ).json()
    list_s = time.perf_counter() - started

    expected_report = oracle.expected_report(spaces, bookings, "2026-12")
    assert report == expected_report, "3000 条规模下的 2026-12 月结结果与 oracle 不一致"
    assert report_again == expected_report

    expected_export = oracle.expected_export(spaces, bookings, date_text="2026-12-15")
    rows = list(csv.DictReader(io.StringIO(export_resp.text.lstrip("\ufeff"))))
    assert export_resp.status_code == 200
    assert rows == expected_export, "3000 条规模下的导出结果与 oracle 不一致"

    expected_list = oracle.expected_list(spaces, bookings, date_text="2026-12-15", page=1, page_size=10)
    assert listing["total"] == expected_list["total"]
    assert helpers.ids_of(listing) == helpers.ids_of(expected_list)

    print(
        f"\n[perf] 3000 bookings: report_cold={report_cold_s:.3f}s report_warm={report_warm_s:.3f}s "
        f"export={export_s:.3f}s list={list_s:.3f}s; export_rows={len(rows)}"
    )
    assert report_cold_s < REPORT_COLD_BUDGET_S, f"月结首次查询 {report_cold_s:.2f}s ≥ {REPORT_COLD_BUDGET_S}s"
    assert report_warm_s < REPORT_WARM_BUDGET_S, f"月结重复查询 {report_warm_s:.2f}s ≥ {REPORT_WARM_BUDGET_S}s"
    assert export_s < EXPORT_BUDGET_S, f"导出 {export_s:.2f}s ≥ {EXPORT_BUDGET_S}s"
    assert list_s < LIST_BUDGET_S, f"列表筛选 {list_s:.2f}s ≥ {LIST_BUDGET_S}s"
