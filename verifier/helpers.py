"""verifier 测试共用的小工具（金额解析、截图落盘、按日期/状态计数等）。"""
from __future__ import annotations

import os
from pathlib import Path

ARTIFACT_DIR = Path(os.environ["VERIFIER_ARTIFACT_DIR"]).resolve() if os.environ.get("VERIFIER_ARTIFACT_DIR") else None


def parse_money(text: str) -> int:
    """把页面上的金额文本（如 ¥1,234.50）解析为分。"""
    cleaned = text.replace("¥", "").replace("￥", "").replace(",", "").replace(" ", "").strip()
    return int(round(float(cleaned) * 100))


def save_screenshot(page, filename: str) -> None:
    """若设置了 VERIFIER_ARTIFACT_DIR，则把页面截图落盘（用于视觉留档）。"""
    if ARTIFACT_DIR is None:
        return
    try:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(ARTIFACT_DIR / filename), full_page=True)
    except Exception:
        pass


def booking_by_id(client, booking_id: int) -> dict:
    resp = client.get(f"/api/bookings/{booking_id}")
    assert resp.status_code == 200, f"GET /api/bookings/{booking_id} -> {resp.status_code} {resp.text[:200]}"
    return resp.json()


def create_booking(client, *, space_id: int, customer_name: str, start: str, end: str):
    return client.post(
        "/api/bookings",
        json={
            "space_id": space_id,
            "customer_name": customer_name,
            "start_at": start,
            "end_at": end,
        },
    )


def assert_created(resp) -> dict:
    assert resp.status_code == 201, f"POST /api/bookings -> {resp.status_code} {resp.text[:300]}"
    return resp.json()


def ids_of(payload: dict) -> list[int]:
    return [int(item["id"]) for item in payload["items"]]


def all_items(client, **params) -> list[dict]:
    """按给定筛选取全部条目（page_size=100 逐页取完）。"""
    page = 1
    items: list[dict] = []
    while True:
        query = dict(params)
        query.update({"page": page, "page_size": 100})
        payload = client.get("/api/bookings", params=query).json()
        items.extend(payload["items"])
        if page >= payload["pages"]:
            break
        page += 1
    return items
