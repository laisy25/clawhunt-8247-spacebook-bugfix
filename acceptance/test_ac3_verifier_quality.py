"""验收 3：verifier 由工程师独立设计并复核，覆盖功能与回归测试，含正确性检查；
适用时含性能、视觉交互检查。"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

from accept_helpers import DOCS, REPO_ROOT, TASK_DIR, WORKSPACE, EVIDENCE

VERIFIER_DIR = REPO_ROOT / "verifier"
REQUIRED_DIMENSIONS = {
    "timezone": "时区与自然日归属",
    "pagination": "排序、筛选与分页",
    "conflict": "时段冲突与修改/取消",
    "billing": "拆段计费与 half-up 舍入",
    "report": "月结汇总与缓存一致性",
    "export": "CSV 导出",
    "validation": "入参校验与错误码",
    "regression": "既有功能回归",
    "property": "独立 Oracle 属性对照",
    "performance": "性能预算",
    "ui": "页面交互与跨时区展示（E2E）",
}


def _load_rubric():
    spec = importlib.util.spec_from_file_location("verifier_rubric_accept", VERIFIER_DIR / "rubric.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_verifier_covers_functional_regression_correctness_performance_and_ui():
    rubric = _load_rubric()
    categories = rubric.CATEGORIES
    keys = {c["key"] for c in categories}
    assert set(REQUIRED_DIMENSIONS) <= keys, f"缺少验收维度：{set(REQUIRED_DIMENSIONS) - keys}"
    assert sum(c["weight"] for c in categories) == 100, "维度权重合计应为 100"
    ui = next(c for c in categories if c["key"] == "ui")
    assert ui.get("e2e") is True and ui["weight"] >= 10, "E2E 应为正式必测项且权重足够"

    for category in categories:
        test_file = VERIFIER_DIR / "tests" / f"{category['module']}.py"
        assert test_file.exists(), f"维度 {category['key']} 缺少用例文件 {test_file.name}"
        src = test_file.read_text(encoding="utf-8")
        assert re.search(r"(?m)^def test_", src), f"{test_file.name} 没有测试函数"

    # 正确性检查：独立 oracle，不 import 被测代码、不读取 workspace 的演示数据
    oracle_src = (VERIFIER_DIR / "oracle.py").read_text(encoding="utf-8")
    for fn in [
        "def expected_list",
        "def expected_report",
        "def expected_export",
        "def segment_amount_cents",
        "def split_local_days",
        "def booking_amount_cents",
    ]:
        assert fn in oracle_src, f"oracle.py 缺少独立参考模型函数：{fn}"
    assert not re.search(r"(?m)^\s*(from app|import app)\b", oracle_src), "oracle 不应 import 被测实现"

    # 隐藏用例全部黑盒：不 import 被测包、不依赖 workspace/data/seed.json
    for test_file in sorted((VERIFIER_DIR / "tests").glob("test_*.py")):
        src = test_file.read_text(encoding="utf-8")
        assert not re.search(r"(?m)^\s*(from app|import app)\b", src), f"{test_file.name} import 了被测代码（非黑盒）"
        assert "data/seed.json" not in src, f"{test_file.name} 依赖了 workspace 的演示数据"
    conftest_src = (VERIFIER_DIR / "conftest.py").read_text(encoding="utf-8")
    assert "subprocess.Popen" in conftest_src and '"run.py"' in conftest_src, "verifier 应以子进程黑盒方式启动被测服务"
    assert "VERIFIER_SUBMISSION_DIR" in conftest_src

    # 隐藏 fixture 与演示数据不同（防硬编码）：seed_api / seed_e2e 为 verifier 自有，property / perf 运行时生成
    assert (VERIFIER_DIR / "data" / "seed_api.json").exists()
    assert (VERIFIER_DIR / "data" / "seed_e2e.json").exists()
    generators_src = (VERIFIER_DIR / "data" / "generators.py").read_text(encoding="utf-8")
    assert "def property_seed" in generators_src and "def perf_seed" in generators_src
    assert "random.Random" in generators_src

    # 性能检查（3000 条规模 + 正确性对照，防伪优化）
    perf_src = (VERIFIER_DIR / "tests" / "test_performance.py").read_text(encoding="utf-8")
    for token in ["REPORT_COLD_BUDGET_S", "EXPORT_BUDGET_S", "LIST_BUDGET_S", "expected_report", "expected_export"]:
        assert token in perf_src, f"性能用例缺少：{token}"

    # 视觉交互检查：Playwright 无头 Chromium，且覆盖非 UTC+8 浏览器时区
    ui_src = (VERIFIER_DIR / "tests" / "test_ui_e2e.py").read_text(encoding="utf-8")
    for token in ["America/Los_Angeles", "Asia/Shanghai", "timezone_id", "save_screenshot", "create-submit", "cancel-btn"]:
        assert token in ui_src, f"E2E 用例缺少：{token}"
    conftest_src = (VERIFIER_DIR / "conftest.py").read_text(encoding="utf-8")
    assert "sync_playwright" in conftest_src and "chromium.launch" in conftest_src

    # 反规避设计：隐藏种子/随机种子/动态新建/独立 oracle/无内部导入
    verifier_readme = (VERIFIER_DIR / "README.md").read_text(encoding="utf-8")
    for token in ["硬编码", "oracle", "替代实现", "部分修复", "空提交", "反规避"]:
        assert token in verifier_readme, f"verifier/README 缺少反规避说明：{token}"


def test_independent_review_record_and_run_evidence_consistent():
    """独立复核记录：复核人、复核范围、实跑矩阵、发现与处置；与 evidence/ 的原始输出一致。"""
    review_path = DOCS / "VERIFIER_REVIEW.md"
    assert review_path.exists(), "缺少 docs/VERIFIER_REVIEW.md"
    review = review_path.read_text(encoding="utf-8")
    assert len(review) > 1200, "复核记录过短"
    for token in ["独立复核", "复核人", "复核范围", "参考解", "初始状态", "空提交", "部分修复", "替代实现", "反规避", "未处置：0"]:
        assert token in review, f"复核记录缺少：{token}"
    # 复核记录里应体现「独立实现」的通过结果
    assert "独立解题" in review or "独立实现" in review

    # evidence 的原始输出与声明一致（真实跑过，而非口头声称）
    reference = (EVIDENCE / "reference_pass.txt").read_text(encoding="utf-8")
    initial = (EVIDENCE / "initial_fail.txt").read_text(encoding="utf-8")
    empty = (EVIDENCE / "empty_fail.txt").read_text(encoding="utf-8")
    partial = (EVIDENCE / "partial_fail.txt").read_text(encoding="utf-8")
    alt = (EVIDENCE / "alt_pass.txt").read_text(encoding="utf-8")

    assert "RESOLVED（通过）" in reference and "NOT RESOLVED" not in reference, "参考解证据应显示通过"
    assert "NOT RESOLVED" in initial, "初始状态证据应显示未通过"
    assert "NOT RESOLVED" in empty and "submission_incomplete" in empty, "空提交证据应显示因提交不完整而未通过"
    assert "NOT RESOLVED" in partial, "部分修复证据应显示未通过"
    assert "RESOLVED（通过）" in alt and "NOT RESOLVED" not in alt, "替代实现证据应显示通过"

    # 参考解与替代实现都是全量通过（含 E2E），且抓手是真实用例
    assert "E2E：启用" in reference and "E2E：启用" in alt
    assert re.search(r"通过 \d+｜失败 0｜错误 0｜跳过 0", reference), "参考解应为全部用例通过"
    assert re.search(r"通过 \d+｜失败 0｜错误 0｜跳过 0", alt), "替代实现应为全部用例通过"

    # 证据 JSON 与原始输出互相印证
    import json

    for name, expected in [
        ("reference_pass.json", True),
        ("initial_fail.json", False),
        ("empty_fail.json", False),
        ("partial_fail.json", False),
        ("alt_pass.json", True),
    ]:
        path = EVIDENCE / name
        assert path.exists(), f"缺少 evidence/{name}"
        report = json.loads(path.read_text(encoding="utf-8"))
        assert report["resolved"] is expected, f"{name}.resolved 应为 {expected}"
        assert report["task"] == "8247"

    # verifier 的 E2E 截图留档
    ui_dir = EVIDENCE / "ui"
    shots = list(ui_dir.glob("*.png")) if ui_dir.exists() else []
    assert shots, "缺少 E2E 页面截图留档 evidence/ui/*.png"
    assert any(shot.stat().st_size > 20000 for shot in shots)
