"""验收 1：一道完整的题 —— 任务说明、初始 workspace、参考解、verifier 齐全，且各自真实可用。"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from accept_helpers import (
    EVIDENCE,
    REF_PATCH,
    REPO_ROOT,
    TASK_DIR,
    WORKSPACE,
    apply_patch,
    clean_env,
    copy_workspace,
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_task_statement_and_all_five_parts_present():
    task_md = TASK_DIR / "TASK.md"
    assert task_md.exists(), "缺少 task/TASK.md（任务说明）"
    task_text = _read(task_md)
    assert len(task_text) > 2500, "任务说明过短，缺少必要的场景与验收信息"
    for keyword in ["语言", "软件形态", "应用领域", "任务类型", "背景与运行方式", "现场反馈", "提交与验收"]:
        assert keyword in task_text, f"任务说明缺少「{keyword}」"
    assert "python run.py" in task_text and "pytest" in task_text and "verifier/run_verifier.py" in task_text

    # 初始 workspace：可独立启动的完整项目
    for rel in [
        "run.py",
        "requirements.txt",
        "README.md",
        "pytest.ini",
        "app/main.py",
        "app/api.py",
        "app/services.py",
        "app/repository.py",
        "app/pricing.py",
        "app/timeutil.py",
        "app/db.py",
        "frontend/index.html",
        "frontend/app.js",
        "frontend/format.js",
        "frontend/api.js",
        "frontend/styles.css",
        "docs/BUSINESS_RULES.md",
        "docs/API.md",
        "data/seed.json",
        "scripts/gen_seed.py",
        "tests/test_basic.py",
    ]:
        assert (WORKSPACE / rel).exists(), f"初始 workspace 缺少 {rel}"

    seed = json.loads(_read(WORKSPACE / "data" / "seed.json"))
    assert len(seed["spaces"]) == 4, "演示数据应有 4 个空间"
    assert len(seed["bookings"]) == 24, "演示数据应有 24 条预约"
    rules = _read(WORKSPACE / "docs" / "BUSINESS_RULES.md")
    for clause in ["UTC+08:00", "半开区间", "拆段", "half-up", "有交集", "data-testid", "不依赖浏览器所在时区"]:
        assert clause in rules, f"业务规则缺少关键条款：{clause}"
    api_doc = _read(WORKSPACE / "docs" / "API.md")
    for clause in ["/api/bookings", "/api/reports/monthly", "/api/export/bookings.csv", "SLOT_CONFLICT", "APP_DB_PATH", "APP_SEED_FILE"]:
        assert clause in api_doc, f"接口契约缺少：{clause}"

    # 参考解
    assert REF_PATCH.exists() and REF_PATCH.stat().st_size > 5000
    ref_readme = TASK_DIR / "reference_solution" / "README.md"
    assert ref_readme.exists() and len(_read(ref_readme)) > 800
    fixed_files = sorted(p for p in (TASK_DIR / "reference_solution" / "fixed_files").rglob("*") if p.is_file())
    assert len(fixed_files) >= 7, "参考解应包含 7 个修复后文件"

    # verifier
    verifier = REPO_ROOT / "verifier"
    for rel in ["run_verifier.py", "conftest.py", "oracle.py", "rubric.py", "requirements.txt", "README.md"]:
        assert (verifier / rel).exists(), f"verifier 缺少 {rel}"
    test_files = sorted((verifier / "tests").glob("test_*.py"))
    assert len(test_files) >= 11, f"verifier 隐藏用例文件不足：{len(test_files)}"
    assert (verifier / "data" / "seed_api.json").exists()
    assert (verifier / "data" / "seed_e2e.json").exists()
    assert (verifier / "data" / "generators.py").exists()

    # 来源授权 + 独立复核 + 总 README
    for rel in ["docs/SOURCES_AND_LICENSE.md", "docs/VERIFIER_REVIEW.md", "LICENSE", "README.md"]:
        assert (REPO_ROOT / rel).exists(), f"缺少 {rel}"

    # 实跑证据（三次原始输出 + 变体证据）
    for name in ["reference_pass.txt", "initial_fail.txt", "empty_fail.txt", "partial_fail.txt", "alt_pass.txt", "tests.txt"]:
        path = EVIDENCE / name
        assert path.exists() and path.stat().st_size > 200, f"缺少实跑证据 evidence/{name}"


def test_reference_solution_is_real_complete_and_keeps_visible_tests_green():
    """参考解是真实补丁：能干净应用、改动多个层次、不删改既有测试、应用后既有用例仍通过。"""
    with tempfile.TemporaryDirectory(prefix="accept-ac1-") as tmp:
        sub = copy_workspace(Path(tmp) / "ws")
        before = {
            p.relative_to(sub).as_posix(): p.read_bytes()
            for p in sub.rglob("*")
            if p.is_file() and "__pycache__" not in str(p)
        }
        applied = apply_patch(sub, REF_PATCH)
        assert applied.returncode == 0, f"参考解补丁无法应用：{applied.stderr[:500]}"
        after = {
            p.relative_to(sub).as_posix(): p.read_bytes()
            for p in sub.rglob("*")
            if p.is_file() and "__pycache__" not in str(p)
        }
        changed = {rel for rel in after if before.get(rel) != after[rel]}
        expected_changed = {
            "app/timeutil.py",
            "app/pricing.py",
            "app/repository.py",
            "app/services.py",
            "frontend/format.js",
            "frontend/api.js",
            "frontend/app.js",
        }
        assert expected_changed <= changed, f"参考解未覆盖预期层次：缺 {expected_changed - changed}"
        assert not any(rel.startswith("tests/") for rel in changed), "参考解不应删改既有测试"
        assert not any(rel.startswith("docs/") for rel in changed), "参考解不应改需求文档来迁就实现"

        proc = subprocess.run(
            [sys.executable, "-m", "pytest"],
            cwd=str(sub),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=clean_env(),
            timeout=120,
        )
        out = (proc.stdout or "") + (proc.stderr or "")
        assert proc.returncode == 0, f"应用参考解后既有测试失败：{out[-800:]}"
        assert "6 passed" in out, f"既有测试数量异常：{out[-300:]}"
