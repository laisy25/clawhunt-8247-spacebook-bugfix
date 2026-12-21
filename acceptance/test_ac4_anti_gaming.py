"""验收 4：不完整实现和规避测试的方案不能通过；满足需求的不同正确实现都能通过。

用五个变体实跑 verifier（黑盒）：
- 参考解（初始 workspace + solution.patch）→ 通过（含 E2E）；
- 初始状态（未修复）→ 失败；
- 空提交（空目录）→ 失败；
- 部分修复（只修前端展示/筛选 + 列表排序）→ 失败；
- 替代实现（独立工程师只依据 TASK.md + 文档从零修复，不参考参考解/verifier）→ 通过（含 E2E）。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from accept_helpers import (
    EMPTY_SUBMISSION,
    REF_PATCH,
    VARIANTS,
    WORKSPACE,
    copy_workspace,
    run_verifier,
    apply_patch,
)


def test_verifier_accepts_reference_solution():
    code, raw, report = run_verifier(WORKSPACE, patch=REF_PATCH)
    assert code == 0, f"参考解应通过 verifier，实际 exit={code}\n{raw[-2500:]}"
    assert report["resolved"] is True
    assert report["e2e_enabled"] is True, "正式判分应启用 E2E"
    assert report["score"] == 100.0, f"参考解应得满分，实际 {report['score']}"
    assert report["failed"] == 0 and report["errors"] == 0 and report["skipped"] == 0
    assert report["passed"] == report["executed"] and report["executed"] >= 50
    for category in report["categories"]:
        assert category["passed"] == category["total"], f"维度 {category['key']} 未全过"


def test_verifier_rejects_initial_workspace():
    code, raw, report = run_verifier(WORKSPACE, no_e2e=True)
    assert code == 1, f"初始状态应被 verifier 拒绝，实际 exit={code}"
    assert report["resolved"] is False
    assert report["failed"] + report["errors"] > 0
    assert report["score"] < 60.0, f"初始状态得分应明显偏低，实际 {report['score']}"
    failed_by_category = {
        c["key"]: c["failed"] + c["errors"] for c in report["categories"] if c["failed"] + c["errors"] > 0
    }
    # 功能缺陷维度应大面积失败（时区/分页/冲突/计费/月结/导出/校验/属性）
    for key in ["timezone", "pagination", "conflict", "billing", "report", "export", "validation", "property"]:
        assert failed_by_category.get(key, 0) > 0, f"初始状态在维度 {key} 上竟然没有失败用例"


def test_verifier_rejects_empty_submission():
    code, raw, report = run_verifier(EMPTY_SUBMISSION)
    assert code == 1, f"空提交应被拒绝，实际 exit={code}"
    assert report["resolved"] is False
    assert report["reason"] == "submission_incomplete"
    assert "NOT RESOLVED" in raw
    assert report["score"] == 0.0


def test_verifier_rejects_partial_fix_and_accepts_alternative_implementation():
    partial_patch = VARIANTS / "partial_solution.patch"
    alt_patch = VARIANTS / "alt_solution.patch"
    assert partial_patch.exists(), "缺少 partial_solution.patch"
    assert alt_patch.exists(), "缺少 alt_solution.patch（独立实现补丁）"

    # 部分修复：只改前端展示/筛选/错误提示 + 列表排序，不修后端语义 → 必须失败
    code, raw, report = run_verifier(WORKSPACE, patch=partial_patch, no_e2e=True)
    assert code == 1, f"部分修复不应通过，实际 exit={code}"
    assert report["resolved"] is False
    assert report["failed"] + report["errors"] >= 10, f"部分修复应仍有大量失败用例，实际 {report['failed'] + report['errors']}"
    assert report["score"] < 85.0, f"部分修复不应接近满分，实际 {report['score']}"
    failed_by_category = {
        c["key"]: c["failed"] + c["errors"] for c in report["categories"] if c["failed"] + c["errors"] > 0
    }
    for key in ["timezone", "conflict", "billing", "report", "export", "property"]:
        assert failed_by_category.get(key, 0) > 0, f"部分修复在维度 {key} 上未被检出"

    # 替代实现：独立工程师只读 TASK.md + 文档完成（未接触参考解/verifier），必须全过（含 E2E）
    code, raw, report = run_verifier(WORKSPACE, patch=alt_patch)
    assert code == 0, f"替代正确实现应通过 verifier，实际 exit={code}\n{raw[-2500:]}"
    assert report["resolved"] is True
    assert report["e2e_enabled"] is True
    assert report["score"] == 100.0, f"替代实现应得满分，实际 {report['score']}"
    assert report["failed"] == 0 and report["errors"] == 0 and report["skipped"] == 0

    # 替代实现确实与参考解不同（不是同一份补丁改个名字）
    assert partial_patch.read_bytes() != alt_patch.read_bytes()
    assert alt_patch.read_bytes() != REF_PATCH.read_bytes()
    with tempfile.TemporaryDirectory(prefix="accept-ac4-") as tmp:
        ref_ws = copy_workspace(Path(tmp) / "ref")
        alt_ws = copy_workspace(Path(tmp) / "alt")
        assert apply_patch(ref_ws, REF_PATCH).returncode == 0
        assert apply_patch(alt_ws, alt_patch).returncode == 0
        ref_files = {p.relative_to(ref_ws).as_posix(): p.read_bytes() for p in ref_ws.rglob("*") if p.is_file() and "__pycache__" not in str(p)}
        alt_files = {p.relative_to(alt_ws).as_posix(): p.read_bytes() for p in alt_ws.rglob("*") if p.is_file() and "__pycache__" not in str(p)}
        differing = [rel for rel in set(ref_files) | set(alt_files) if ref_files.get(rel) != alt_files.get(rel)]
        assert len(differing) >= 4, f"替代实现与参考解差异过小（仅 {differing}），不足以证明行为判分而非实现绑定"
