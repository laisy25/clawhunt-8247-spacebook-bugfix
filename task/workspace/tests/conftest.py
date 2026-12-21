"""测试夹具：每个用例使用独立的临时 SQLite 数据库与空白种子（仅空间，无预约）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

SPACES = [
    {"id": 1, "name": "静音工位 A-01", "hourly_rate_cents": 4850},
    {"id": 2, "name": "静音工位 A-02", "hourly_rate_cents": 4850},
    {"id": 3, "name": "会议室·青竹（6 人）", "hourly_rate_cents": 12800},
    {"id": 4, "name": "会议室·远山（12 人）", "hourly_rate_cents": 16800},
]


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    seed_file = tmp_path / "seed.json"
    seed_file.write_text(json.dumps({"spaces": SPACES, "bookings": []}), encoding="utf-8")
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SEED_FILE", str(seed_file))

    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
