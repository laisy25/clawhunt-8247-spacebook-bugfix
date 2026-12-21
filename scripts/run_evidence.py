#!/usr/bin/env python3
"""实跑证据生成器：对参考解 / 初始状态 / 空提交 / 部分修复 / 替代实现分别运行 verifier，
把**原始 stdout+stderr** 原样写入 evidence/（UTF-8 / LF），并写出对应 JSON 报告。

用法：
    python scripts/run_evidence.py                 # 跑全部五个变体
    python scripts/run_evidence.py --only reference,initial
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
VERIFIER = ROOT / "verifier" / "run_verifier.py"
WORKSPACE = ROOT / "task" / "workspace"
REF_PATCH = ROOT / "task" / "reference_solution" / "solution.patch"
VARIANTS = ROOT / "task" / "reference_solution" / "variants"
EMPTY_SUBMISSION = ROOT / "task" / "empty_submission"

CASES = [
    {
        "key": "reference",
        "label": "参考解（初始 workspace + solution.patch）→ 期望全过",
        "args": ["--workspace", str(WORKSPACE), "--patch", str(REF_PATCH), "--artifact-dir", str(EVIDENCE / "ui")],
        "text": "reference_pass.txt",
        "json": "reference_pass.json",
        "expect_exit": 0,
    },
    {
        "key": "initial",
        "label": "初始状态（未修复的 workspace）→ 期望失败",
        "args": ["--workspace", str(WORKSPACE)],
        "text": "initial_fail.txt",
        "json": "initial_fail.json",
        "expect_exit": 1,
    },
    {
        "key": "empty",
        "label": "空提交（空目录）→ 期望失败",
        "args": ["--workspace", str(EMPTY_SUBMISSION)],
        "text": "empty_fail.txt",
        "json": "empty_fail.json",
        "expect_exit": 1,
    },
    {
        "key": "partial",
        "label": "部分修复（只修前端时区展示/筛选与列表排序）→ 期望失败",
        "args": ["--workspace", str(WORKSPACE), "--patch", str(VARIANTS / "partial_solution.patch")],
        "text": "partial_fail.txt",
        "json": "partial_fail.json",
        "expect_exit": 1,
    },
    {
        "key": "alt",
        "label": "替代正确实现（独立写法）→ 期望全过",
        "args": ["--workspace", str(WORKSPACE), "--patch", str(VARIANTS / "alt_solution.patch"), "--artifact-dir", str(EVIDENCE / "ui-alt")],
        "text": "alt_pass.txt",
        "json": "alt_pass.json",
        "expect_exit": 0,
    },
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="", help="逗号分隔的变体 key：reference,initial,empty,partial,alt")
    parser.add_argument("--no-e2e", action="store_true", help="快速模式（不跑 E2E，仅用于调试）")
    args = parser.parse_args()
    selected = [c for c in CASES if not args.only or c["key"] in {k.strip() for k in args.only.split(",")}]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    failures = []
    child_env = os.environ.copy()
    child_env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    for key in list(child_env):
        if key.lower() in {"http_proxy", "https_proxy", "all_proxy", "no_proxy", "node_use_env_proxy"}:
            child_env.pop(key, None)
    for case in selected:
        cmd = [sys.executable, str(VERIFIER), *case["args"], "--json", str(EVIDENCE / case["json"])]
        if args.no_e2e:
            cmd.append("--no-e2e")
        print(f"\n### [{case['key']}] {case['label']}")
        print("命令：", " ".join(cmd))
        started = time.time()
        proc = subprocess.run(
            cmd, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace", env=child_env
        )
        duration = time.time() - started
        raw = (proc.stdout or "") + (proc.stderr or "")
        raw_path = EVIDENCE / case["text"]
        raw_path.write_text(raw.replace("\r\n", "\n"), encoding="utf-8", newline="\n")
        json_path = EVIDENCE / case["json"]
        if json_path.exists():
            report = json.loads(json_path.read_text(encoding="utf-8"))
            print(
                f"  → exit={proc.returncode}｜resolved={report.get('resolved')}｜score={report.get('score')}｜"
                f"passed={report.get('passed')} failed={report.get('failed')} errors={report.get('errors')}｜{duration:.1f}s"
            )
        else:
            print(f"  → exit={proc.returncode}｜无 JSON 报告｜{duration:.1f}s")
        print(f"  原始输出：{raw_path.relative_to(ROOT)}")
        if proc.returncode != case["expect_exit"]:
            failures.append(case["key"])
    if failures:
        print(f"\n❌ 与期望退出码不符的变体：{failures}")
        return 1
    print("\n✅ 所有变体结果与预期一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
