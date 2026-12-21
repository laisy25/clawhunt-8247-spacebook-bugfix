"""验收 2：环境能独立启动并稳定复现。"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

from accept_helpers import WORKSPACE, clean_env, copy_workspace, start_app


def test_workspace_boots_independently_and_serves_contract():
    """干净副本 + 独立数据库/种子：python run.py 可启动，健康检查、静态页面、列表、月结、导出均可用。"""
    with tempfile.TemporaryDirectory(prefix="accept-ac2-run-") as tmp:
        app_dir = copy_workspace(Path(tmp) / "ws")
        with start_app(app_dir) as app:
            assert app.get_json("/api/health") == {"status": "ok"}
            spaces = app.get_json("/api/spaces")["items"]
            assert [s["id"] for s in spaces] == [1, 2, 3, 4]
            assert spaces[0]["hourly_rate_cents"] == 4850

            listing = app.get_json("/api/bookings?page_size=100")
            assert listing["total"] == 24 and len(listing["items"]) == 24
            assert listing["pages"] == 1

            status, body, headers = app.get("/")
            assert status == 200
            html = body.decode("utf-8", errors="replace")
            assert "预约与结算台" in html and 'data-testid="booking-table"' in html
            assert "text/html" in headers.get("content-type", "")

            status, body, headers = app.get("/api/export/bookings.csv")
            assert status == 200
            assert "text/csv" in headers.get("content-type", "")
            first_line = body.decode("utf-8-sig").splitlines()[0]
            assert first_line == "id,space_id,space_name,customer_name,start_local,end_local,duration_minutes,amount_cents,status"

            report = app.get_json("/api/reports/monthly?month=2026-12")
            assert report["month"] == "2026-12"
            assert report["timezone"] == "Asia/Shanghai"
            assert isinstance(report["by_day"], list) and isinstance(report["by_space"], list)

            # 独立数据库文件确实落在临时目录，不污染仓库 data/
            assert (app.tmpdir / "spacebook.db").exists()


def test_clean_restart_is_deterministic_and_visible_tests_pass():
    """两次全新启动（独立 DB + 同一 seed）输出完全一致；干净副本上的现有测试通过。"""
    observations = []
    with tempfile.TemporaryDirectory(prefix="accept-ac2-det-") as tmp:
        app_dir = copy_workspace(Path(tmp) / "ws")
        for _ in range(2):
            with start_app(app_dir) as app:
                observations.append(
                    {
                        "listing": app.get_json("/api/bookings?page_size=100"),
                        "report": app.get_json("/api/reports/monthly?month=2026-12"),
                        "export": app.get("/api/export/bookings.csv")[1].decode("utf-8-sig"),
                    }
                )
        assert observations[0] == observations[1], "两次全新启动的输出不一致（存在未声明的随机性/残留状态）"

        # 现有可见测试在干净副本上可复跑
        proc = subprocess.run(
            [sys.executable, "-m", "pytest"],
            cwd=str(app_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=clean_env(),
            timeout=120,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        assert proc.returncode == 0, f"干净副本上现有测试未通过：{out[-600:]}"
        assert "6 passed" in out
