"""验收维度：列表排序、筛选、分页与 total 自洽（先筛选 → 再排序 → 再分页）。"""
from __future__ import annotations

import helpers

# seed_api 全部 24 条预约按 (start_at ASC, id ASC) 的稳定顺序
FULL_ORDER = [
    108, 122, 106, 119, 118, 115, 107, 109,
    101, 116, 111, 110, 120, 102, 124, 103,
    112, 113, 121, 104, 105, 114, 117, 123,
]


def test_list_order_matches_start_time_then_id(api_client):
    """列表按 (start_at, id) 升序，而不是按录入顺序；同开始时间按 id 升序。"""
    payload = api_client.get("/api/bookings", params={"page_size": 100}).json()
    assert payload["total"] == 24
    assert payload["pages"] == 1
    assert helpers.ids_of(payload) == FULL_ORDER

    # 并列开始时间的样例：106 与 119 都从 2026-12-29 10:00（+08）开始，106 先；108 与 122 都从 09:00 开始，108 先
    order = helpers.ids_of(payload)
    assert order.index(106) < order.index(119)
    assert order.index(108) < order.index(122)
    assert order.index(101) < order.index(116)
    # 按 start_at 单调不减
    starts = [item["start_at"] for item in payload["items"]]
    assert starts == sorted(starts)


def test_pagination_pages_partition_the_sorted_list(api_client):
    """page_size=5 逐页取完应恰好等于完整排序列表；越界页返回空 items 且 total/pages 不变。"""
    collected: list[int] = []
    expected_sizes = [5, 5, 5, 5, 4]  # 24 = 4×5 + 4
    for page, expected_size in enumerate(expected_sizes, start=1):
        payload = api_client.get("/api/bookings", params={"page": page, "page_size": 5}).json()
        assert payload["page"] == page
        assert payload["page_size"] == 5
        assert payload["total"] == 24
        assert payload["pages"] == 5
        assert len(payload["items"]) == expected_size, f"page={page}"
        collected.extend(helpers.ids_of(payload))
    assert collected == FULL_ORDER

    beyond = api_client.get("/api/bookings", params={"page": 6, "page_size": 5}).json()
    assert beyond["items"] == []
    assert beyond["page"] == 6
    assert beyond["total"] == 24
    assert beyond["pages"] == 5


def test_date_filter_is_applied_before_pagination_and_total(api_client):
    """date=2026-12-31 命中 8 条；page_size=3 时应为 3 页（3+3+2），而不是对全量分页后再过滤。"""
    expected_pages = [[102, 124, 103], [112, 113, 121], [104, 105]]
    for page, expected_ids in enumerate(expected_pages, start=1):
        payload = api_client.get(
            "/api/bookings", params={"date": "2026-12-31", "page": page, "page_size": 3}
        ).json()
        assert helpers.ids_of(payload) == expected_ids, f"page={page}"
        assert payload["total"] == 8
        assert payload["pages"] == 3
        assert payload["page_size"] == 3

    # 2026-12-30 命中 7 条
    payload = api_client.get("/api/bookings", params={"date": "2026-12-30", "page_size": 100}).json()
    assert payload["total"] == 7
    assert helpers.ids_of(payload) == [101, 116, 111, 110, 120, 102, 124]


def test_status_and_space_filters_combine_with_date(api_client):
    cancelled = api_client.get("/api/bookings", params={"status": "cancelled", "page_size": 100}).json()
    assert cancelled["total"] == 3
    assert helpers.ids_of(cancelled) == [122, 120, 121]

    space3 = api_client.get("/api/bookings", params={"space_id": 3, "page_size": 100}).json()
    assert space3["total"] == 6
    assert helpers.ids_of(space3) == [106, 115, 111, 121, 104, 123]

    space2_confirmed = api_client.get(
        "/api/bookings", params={"space_id": 2, "status": "confirmed", "page_size": 100}
    ).json()
    assert helpers.ids_of(space2_confirmed) == [119, 107, 116, 124, 103, 113]

    combined = api_client.get(
        "/api/bookings",
        params={"date": "2026-12-31", "status": "confirmed", "page_size": 100},
    ).json()
    assert combined["total"] == 7
    assert helpers.ids_of(combined) == [102, 124, 103, 112, 113, 104, 105]


def test_page_size_bounds_and_page_metadata(api_client):
    one = api_client.get("/api/bookings", params={"page_size": 1}).json()
    assert len(one["items"]) == 1
    assert one["items"][0]["id"] == FULL_ORDER[0]
    assert one["total"] == 24 and one["pages"] == 24

    many = api_client.get("/api/bookings", params={"page_size": 100}).json()
    assert len(many["items"]) == 24
    assert many["pages"] == 1
