#!/usr/bin/env python3
"""ClawHunt #8247 verifier 入口：对一份提交（workspace 目录，或 workspace + patch）做黑盒判分。

用法：
    python verifier/run_verifier.py --workspace <提交目录> [--patch <修复补丁>] [--json <报告路径>]
                                          [--artifact-dir <截图目录>] [--no-e2e] [--keep-tmp] [--timeout 900]

行为：
1. 把 `<提交目录>` 复制到临时目录（忽略 .git / 缓存 / 数据库文件）；若给了 `--patch`，在临时副本上
   `git apply -p1` 应用补丁（参考解 / 变体都用这一方式复现）。
2. 以子进程方式启动被测实现（`python run.py`）并按模块注入 verifier 自己的种子数据（独立于 workspace 的
   data/seed.json），通过 HTTP + CSV + 无头 Chromium 页面做黑盒验收。
3. 打印 pytest 原始输出、逐用例结果、维度得分与总结论；写 JSON 报告；`resolved` 时退出码 0，否则 1。

判分口径见 verifier/rubric.py 与 verifier/README.md。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

VERIFIER_DIR = Path(__file__).resolve().parent
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

from rubric import CATEGORIES  # noqa: E402

REQUIRED_ENTRIES = ["run.py", "app", "frontend"]
IGNORE_COPY = shutil.ignore_patterns(
    ".git", "__pycache__", "*.pyc", ".pytest_cache", "*.db", "*.db-journal", "*.db-wal", "*.db-shm", ".venv", "venv", "node_modules", ".mypy_cache"
)


def copy_submission(workspace: Path, target: Path) -> None:
    shutil.copytree(workspace, target, ignore=IGNORE_COPY)


def parse_junit(junit_path: Path) -> list[dict]:
    if not junit_path.exists():
        return []
    try:
        tree = ET.parse(junit_path)
    except ET.ParseError:
        return []
    root = tree.getroot()
    tests = []
    for case in root.iter("testcase"):
        outcome = "passed"
        detail = ""
        for child in case:
            tag = child.tag.split("}")[-1]
            if tag == "failure":
                outcome = "failed"
                detail = (child.get("message") or "")[:500]
            elif tag == "error":
                outcome = "error"
                detail = (child.get("message") or "")[:500]
            elif tag == "skipped":
                outcome = "skipped"
                detail = (child.get("message") or "")[:300]
        tests.append(
            {
                "classname": case.get("classname", ""),
                "name": case.get("name", ""),
                "time": float(case.get("time", "0") or 0),
                "outcome": outcome,
                "detail": detail,
            }
        )
    return tests


def print_summary(report: dict) -> None:
    print("\n" + "=" * 78)
    print("判分摘要（维度权重合计 100；resolved = 所有启用的必测项全部通过）")
    print("=" * 78)
    print(f"{'维度':<26}{'权重':>6}{'通过/总数':>12}{'得分':>9}")
    for bucket in report["categories"]:
        ratio = f"{bucket['passed']}/{bucket['total']}"
        print(f"{bucket['title']:<26}{bucket['weight']:>6}{ratio:>12}{bucket['score']:>9.1f}")
    print("-" * 78)
    print(
        f"用例：{report['executed']} 个｜通过 {report['passed']}｜失败 {report['failed']}｜"
        f"错误 {report['errors']}｜跳过 {report['skipped']}"
    )
    print(f"总分：{report['score']} / {report['max_score']}｜E2E：{'启用' if report['e2e_enabled'] else '未启用（快速模式）'}")
    print(f"结论：{'✅ RESOLVED（通过）' if report['resolved'] else '❌ NOT RESOLVED（未通过）'}")
    print("=" * 78)


def main() -> int:
    # 统一以 UTF-8 输出，避免 Windows 管道/重定向时中文被按 ANSI 编码（GBK）写出导致乱码
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass
    parser = argparse.ArgumentParser(description="ClawHunt #8247 verifier")
    parser.add_argument("--workspace", required=True, help="提交目录（初始 workspace 或解题后的 workspace）")
    parser.add_argument("--patch", default=None, help="可选：在提交副本上应用的 unified diff（git apply -p1）")
    parser.add_argument("--json", default=None, help="可选：判分报告 JSON 输出路径")
    parser.add_argument("--artifact-dir", default=None, help="可选：截图等产物输出目录")
    parser.add_argument("--no-e2e", action="store_true", help="跳过 Playwright E2E（仅用于快速自检 / 无浏览器环境）")
    parser.add_argument("--keep-tmp", action="store_true", help="保留临时提交目录用于排查")
    parser.add_argument("--timeout", type=int, default=900, help="pytest 超时秒数（默认 900）")
    parser.add_argument("--skip-layout-check", action="store_true", help="即使缺少入口文件也继续（调试用）")
    args = parser.parse_args()

    started_at = time.time()
    workspace = Path(args.workspace).resolve()
    report: dict = {
        "task": "8247",
        "workspace": str(workspace),
        "patch": str(Path(args.patch).resolve()) if args.patch else None,
        "e2e_enabled": not args.no_e2e,
        "resolved": False,
        "score": 0.0,
        "reason": None,
    }

    def fail_early(reason: str, message: str) -> int:
        report["reason"] = reason
        report["message"] = message
        report["duration_s"] = round(time.time() - started_at, 2)
        print(f"\n❌ 提交无法进入判分：{message}")
        print(f"   结论：❌ NOT RESOLVED（{reason}）")
        if args.json:
            Path(args.json).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 1

    if not workspace.is_dir():
        return fail_early("workspace_not_found", f"提交目录不存在：{workspace}")
    if not args.skip_layout_check:
        missing = [name for name in REQUIRED_ENTRIES if not (workspace / name).exists()]
        if missing:
            return fail_early(
                "submission_incomplete",
                f"提交缺少必要入口/目录：{missing}（空提交或未实现的可运行应用无法通过判分）",
            )

    tmp_root = Path(tempfile.mkdtemp(prefix="spacebook-verify-"))
    submission = tmp_root / "submission"
    try:
        copy_submission(workspace, submission)
    except Exception as exc:  # pragma: no cover
        return fail_early("copy_failed", f"复制提交失败：{exc}")

    if args.patch:
        patch_path = Path(args.patch).resolve()
        if not patch_path.exists():
            return fail_early("patch_not_found", f"补丁文件不存在：{patch_path}")
        apply = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "apply", "-p1", "--whitespace=nowarn", str(patch_path)],
            cwd=str(submission),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if apply.returncode != 0:
            return fail_early(
                "patch_apply_failed",
                f"补丁无法应用到提交副本：{apply.stderr.strip()[:1200] or apply.stdout.strip()[:1200]}",
            )
        print(f"已应用补丁：{patch_path.name} → 临时提交副本 {submission}")

    junit_path = tmp_root / "junit.xml"
    env = os.environ.copy()
    # 去掉代理变量：被测服务、httpx 客户端与 Chromium 都只访问 127.0.0.1，避免本机代理干扰回环请求
    for key in list(env):
        if key.lower() in {"http_proxy", "https_proxy", "all_proxy", "no_proxy", "node_use_env_proxy"}:
            env.pop(key, None)
    env.update(
        {
            "VERIFIER_SUBMISSION_DIR": str(submission),
            "VERIFIER_ARTIFACT_DIR": str(Path(args.artifact_dir).resolve()) if args.artifact_dir else "",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "NO_PROXY": "127.0.0.1,localhost,::1",
            "no_proxy": "127.0.0.1,localhost,::1",
        }
    )
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "tests",
        "-q",
        "--tb=short",
        "-rf",
        "-p",
        "no:cacheprovider",
        "-p",
        "no:asyncio",
        "-p",
        "no:randomly",
        "-W",
        "ignore::DeprecationWarning",
        "--junitxml",
        str(junit_path),
    ]
    if args.no_e2e:
        cmd += ["--ignore=tests/test_ui_e2e.py"]

    print(f"被测提交：{submission}")
    print(f"运行命令：{' '.join(cmd)}")
    print("-" * 78)
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(VERIFIER_DIR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout,
        )
        raw_output = (proc.stdout or "") + (proc.stderr or "")
        pytest_exit = proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        raw_output = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(raw_output, bytes):
            raw_output = raw_output.decode("utf-8", errors="replace")
        pytest_exit = -1

    print(raw_output.rstrip())
    print("-" * 78)

    tests = parse_junit(junit_path)
    from rubric import build_report  # 延迟导入，避免与当前目录冲突

    summary = build_report(tests, e2e_enabled=not args.no_e2e)
    report.update(summary)
    report["tests"] = [
        {
            "module": t["classname"],
            "name": t["name"],
            "outcome": t["outcome"],
            "time_s": round(t["time"], 3),
            "detail": t["detail"],
        }
        for t in tests
    ]
    report["pytest_exit_code"] = pytest_exit
    report["timed_out"] = timed_out
    report["duration_s"] = round(time.time() - started_at, 2)
    if timed_out:
        report["resolved"] = False
        report["reason"] = "timeout"
    elif pytest_exit not in (0, 1) and not tests:
        report["resolved"] = False
        report["reason"] = "pytest_internal_error"

    if tests:
        print("\n逐用例结果：")
        for test in tests:
            tag = {"passed": "PASS", "failed": "FAIL", "error": "ERR ", "skipped": "SKIP"}[test["outcome"]]
            print(f"  [{tag}] {test['classname']}::{test['name']} ({test['time']:.2f}s)")
            if test["outcome"] in ("failed", "error") and test["detail"]:
                print(f"         ↳ {test['detail'].replace(chr(10), ' ')[:240]}")

    print_summary(report)

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"报告已写入：{args.json}")

    if args.keep_tmp:
        print(f"临时目录保留：{tmp_root}")
    else:
        shutil.rmtree(tmp_root, ignore_errors=True)

    return 0 if report["resolved"] else 1


if __name__ == "__main__":
    sys.exit(main())
