"""页面交互与视觉留档（Playwright / Chromium，无头）。

覆盖：
- 页面按运营时区 UTC+8 展示与处理时间，不随浏览器时区改变（上海 / 洛杉矶两种时区上下文）；
- 日期筛选、排序、翻页、月度结算展示与接口一致；
- 新建（跨零点）、冲突提示、取消预约后的列表与月结刷新（前后端联动）。
"""
from __future__ import annotations

import httpx
import pytest

import oracle
from helpers import parse_money, save_screenshot


# ---------------------------------------------------------------------------
# 页面操作辅助
# ---------------------------------------------------------------------------

def _row_ids(page):
    return [
        int(el.get_attribute("data-booking-id"))
        for el in page.locator('[data-testid="booking-row"]').all()
    ]


def _wait_ids(page, expected_ids, timeout=8000):
    page.wait_for_function(
        """(ids) => Array.from(document.querySelectorAll('[data-testid="booking-row"]'))
            .map((el) => Number(el.dataset.bookingId)).join(',') === ids.join(',')""",
        arg=list(expected_ids),
        timeout=timeout,
    )


def _wait_money(page, cents, timeout=8000):
    page.wait_for_function(
        """(cents) => {
            const el = document.querySelector('[data-testid="report-total-amount"]');
            if (!el) return false;
            const text = el.textContent.replace(/[¥￥,\\s]/g, '');
            const value = parseFloat(text);
            return !Number.isNaN(value) && Math.round(value * 100) === cents;
        }""",
        arg=int(cents),
        timeout=timeout,
    )


def _search(page, date_value=None, status=None):
    if date_value is not None:
        page.fill('[data-testid="date-filter"]', date_value)
    if status is not None:
        page.select_option('[data-testid="status-filter"]', status)
    page.click('[data-testid="search-btn"]')


def _load_report(page, month):
    page.fill('[data-testid="report-month"]', month)
    page.click('[data-testid="report-load"]')


def _api_report(server, month):
    with httpx.Client(base_url=server.url, timeout=15, trust_env=False) as client:
        resp = client.get("/api/reports/monthly", params={"month": month})
        assert resp.status_code == 200, resp.text[:300]
        return resp.json()


def _api_create(server, payload):
    with httpx.Client(base_url=server.url, timeout=15, trust_env=False) as client:
        resp = client.post("/api/bookings", json=payload)
        assert resp.status_code == 201, f"{resp.status_code} {resp.text[:300]}"
        return resp.json()


# ---------------------------------------------------------------------------
# 用例
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("timezone_id", ["Asia/Shanghai", "America/Los_Angeles"])
def test_ui_display_and_date_filter_independent_of_browser_timezone(open_ui, timezone_id):
    """浏览器在任意时区，页面都按 UTC+8 展示时间，且日期筛选按运营时区自然日交集命中。"""
    _, page = open_ui(timezone_id)
    _search(page, "2026-12-31")
    expected_ids = [313, 314, 317, 315, 316]
    _wait_ids(page, expected_ids)

    info = page.locator('[data-testid="pagination-info"]').inner_text()
    assert "共 5 条" in info and "第 1 / 1 页" in info, f"分页信息不符：{info!r}"

    rows = {}
    for row in page.locator('[data-testid="booking-row"]').all():
        booking_id = int(row.get_attribute("data-booking-id"))
        rows[booking_id] = {
            "start": row.locator('[data-testid="cell-start"]').inner_text().strip(),
            "end": row.locator('[data-testid="cell-end"]').inner_text().strip(),
            "status": row.locator('[data-testid="cell-status"]').inner_text().strip(),
            "amount": parse_money(row.locator('[data-testid="cell-amount"]').inner_text()),
        }

    # 跨零点预约：12-30 22:00 → 12-31 02:00（运营时区）
    assert rows[313]["start"] == "2026-12-30 22:00"
    assert rows[313]["end"] == "2026-12-31 02:00"
    assert rows[313]["amount"] == 9700 + 9700  # 120*4850/60 + 120*4850/60
    # 12-31 凌晨预约（UTC 属 12-30）：必须显示为 12-31 00:30
    assert rows[314]["start"] == "2026-12-31 00:30"
    assert rows[314]["end"] == "2026-12-31 02:00"
    assert rows[315]["start"] == "2026-12-31 10:00"
    assert rows[317]["status"] == "已取消"
    assert 301 not in rows, "12-30 白天的预约不应出现在 12-31 的筛选结果中"


def test_ui_pagination_order_and_controls(open_ui):
    """筛选后按 (开始时间, id) 排序分页：12-30 共 13 条，第 1 页 10 条、第 2 页 3 条，翻页不重不漏。"""
    _, page = open_ui("Asia/Shanghai")
    _search(page, "2026-12-30")
    page1 = [302, 306, 304, 308, 303, 301, 305, 310, 309, 307]
    page2 = [311, 312, 313]
    # 先等筛选结果渲染完成（未筛选时 total=18；注意未筛选的第 1 页 id 恰好与 12-30 的第 1 页相同，
    # 因此必须先等分页信息变为「共 13 条」，不能只等行 id）
    page.wait_for_function(
        """() => {
            const el = document.querySelector('[data-testid="pagination-info"]');
            return el && el.textContent.includes('共 13 条') && el.textContent.includes('第 1 / 2 页');
        }""",
        timeout=8000,
    )
    _wait_ids(page, page1)
    info = page.locator('[data-testid="pagination-info"]').inner_text()
    assert "第 1 / 2 页" in info and "共 13 条" in info, f"分页信息不符：{info!r}"
    assert "共 18 条" not in info
    assert page.locator('[data-testid="prev-page"]').is_disabled()
    assert not page.locator('[data-testid="next-page"]').is_disabled()

    page.click('[data-testid="next-page"]')
    _wait_ids(page, page2)
    page.wait_for_function(
        """() => {
            const el = document.querySelector('[data-testid="pagination-info"]');
            return el && el.textContent.includes('共 13 条') && el.textContent.includes('第 2 / 2 页');
        }""",
        timeout=8000,
    )
    info2 = page.locator('[data-testid="pagination-info"]').inner_text()
    assert "第 2 / 2 页" in info2 and "共 13 条" in info2, f"分页信息不符：{info2!r}"
    assert not page.locator('[data-testid="prev-page"]').is_disabled()
    assert page.locator('[data-testid="next-page"]').is_disabled()

    page.click('[data-testid="prev-page"]')
    _wait_ids(page, page1)


def test_ui_monthly_report_matches_oracle(open_ui, e2e_seed):
    """页面月结（总额 / 时长 / 笔数 / 按日 / 按空间）与 oracle 一致，并留档截图。"""
    _, page = open_ui("Asia/Shanghai")
    expected = oracle.expected_report(e2e_seed["spaces"], e2e_seed["bookings"], "2026-12")

    _load_report(page, "2026-12")
    _wait_money(page, expected["total_amount_cents"])

    assert page.locator('[data-testid="report-total-minutes"]').inner_text().strip() == str(
        expected["total_minutes"]
    )
    assert page.locator('[data-testid="report-total-count"]').inner_text().strip() == str(
        expected["booking_count"]
    )

    day_rows = page.locator('[data-testid="report-day-row"]').all()
    assert len(day_rows) == len(expected["by_day"])
    actual_days = []
    for row in day_rows:
        cells = [cell.strip() for cell in row.locator("td").all_inner_texts()]
        actual_days.append(
            {"date": cells[0], "booking_count": int(cells[1]), "minutes": int(cells[2]), "amount_cents": parse_money(cells[3])}
        )
    assert actual_days == expected["by_day"]

    space_rows = page.locator('[data-testid="report-space-row"]').all()
    assert len(space_rows) == len(expected["by_space"])
    actual_spaces = []
    for row in space_rows:
        cells = [cell.strip() for cell in row.locator("td").all_inner_texts()]
        actual_spaces.append(
            {"space_name": cells[0], "booking_count": int(cells[1]), "minutes": int(cells[2]), "amount_cents": parse_money(cells[3])}
        )
    expected_spaces = [
        {"space_name": s["space_name"], "booking_count": s["booking_count"], "minutes": s["minutes"], "amount_cents": s["amount_cents"]}
        for s in expected["by_space"]
    ]
    assert actual_spaces == expected_spaces

    save_screenshot(page, "ui_report_2026-12.png")


def test_ui_create_cross_midnight_in_foreign_timezone_and_refresh_report(open_ui, e2e_server):
    """洛杉矶时区浏览器下新建跨零点预约：时间按 UTC+8 入参/展示，列表与月结自动刷新。"""
    _, page = open_ui("America/Los_Angeles")
    baseline = _api_report(e2e_server, "2027-01")
    _load_report(page, "2027-01")
    _wait_money(page, baseline["total_amount_cents"])

    page.select_option('[data-testid="create-space"]', "3")
    page.fill('[data-testid="create-customer"]', "跨天验证（示例）")
    page.fill('[data-testid="create-start"]', "2027-01-15T22:00")
    page.fill('[data-testid="create-end"]', "2027-01-16T01:00")
    page.click('[data-testid="create-submit"]')
    page.wait_for_function(
        """() => { const el = document.querySelector('[data-testid="create-message"]');
                   return el && !el.hidden && el.textContent.includes('预约成功'); }""",
        timeout=8000,
    )

    # 会议室·青竹 12800 分/小时：22:00–24:00 计 25600，00:00–01:00 计 12800，合计 38400
    _wait_money(page, baseline["total_amount_cents"] + 38400)

    _search(page, "2027-01-15")
    page.wait_for_function(
        """() => { const rows = document.querySelectorAll('[data-testid="booking-row"]');
                   return rows.length === 1 && rows[0].textContent.includes('跨天验证（示例）'); }""",
        timeout=8000,
    )
    row = page.locator('[data-testid="booking-row"]').first
    assert row.locator('[data-testid="cell-start"]').inner_text().strip() == "2027-01-15 22:00"
    assert row.locator('[data-testid="cell-end"]').inner_text().strip() == "2027-01-16 01:00"
    assert parse_money(row.locator('[data-testid="cell-amount"]').inner_text()) == 38400
    info = page.locator('[data-testid="pagination-info"]').inner_text()
    assert "共 1 条" in info, f"分页信息不符：{info!r}"

    # 2026-12 月结不受该 1 月预约影响
    dec = _api_report(e2e_server, "2026-12")
    _load_report(page, "2026-12")
    _wait_money(page, dec["total_amount_cents"])


def test_ui_conflict_message_and_no_booking_created(open_ui, e2e_server):
    """嵌套冲突（已有 10:00–11:00，新 10:30–11:30）时页面展示含「冲突」的提示，且不新增预约。"""
    existing = _api_create(
        e2e_server,
        {
            "space_id": 2,
            "customer_name": "占位预约（示例）",
            "start_at": "2027-02-11T10:00:00+08:00",
            "end_at": "2027-02-11T11:00:00+08:00",
        },
    )
    _, page = open_ui("Asia/Shanghai")
    page.select_option('[data-testid="create-space"]', "2")
    page.fill('[data-testid="create-customer"]', "冲突验证（示例）")
    page.fill('[data-testid="create-start"]', "2027-02-11T10:30")
    page.fill('[data-testid="create-end"]', "2027-02-11T11:30")
    page.click('[data-testid="create-submit"]')
    page.wait_for_function(
        """() => { const el = document.querySelector('[data-testid="create-message"]');
                   return el && !el.hidden && el.textContent.includes('冲突'); }""",
        timeout=8000,
    )

    _search(page, "2027-02-11")
    _wait_ids(page, [existing["id"]])
    info = page.locator('[data-testid="pagination-info"]').inner_text()
    assert "共 1 条" in info, f"冲突后不应新增预约：{info!r}"


def test_ui_cancel_booking_refreshes_list_and_report(open_ui, e2e_server):
    """取消预约后：行状态变为「已取消」，月结自动刷新为扣减后的金额（缓存与页面都要失效）。"""
    before = _api_report(e2e_server, "2027-02")
    created = _api_create(
        e2e_server,
        {
            "space_id": 1,
            "customer_name": "待取消（示例）",
            "start_at": "2027-02-10T10:00:00+08:00",
            "end_at": "2027-02-10T11:00:00+08:00",
        },
    )
    assert created["amount_cents"] == 4850
    after = _api_report(e2e_server, "2027-02")
    assert after["total_amount_cents"] == before["total_amount_cents"] + 4850

    _, page = open_ui("Asia/Shanghai")
    _load_report(page, "2027-02")
    _wait_money(page, after["total_amount_cents"])
    _search(page, "2027-02-10")
    _wait_ids(page, [created["id"]])

    page.locator(f'[data-booking-id="{created["id"]}"] [data-testid="cancel-btn"]').click()
    page.wait_for_function(
        """(bid) => { const row = document.querySelector(`[data-booking-id="${bid}"]`);
                     return row && row.querySelector('[data-testid="cell-status"]').textContent.trim() === '已取消'; }""",
        arg=created["id"],
        timeout=8000,
    )
    # 取消后月结应自动刷新回取消前的金额（不需要再点「查看结算」）
    _wait_money(page, before["total_amount_cents"])
