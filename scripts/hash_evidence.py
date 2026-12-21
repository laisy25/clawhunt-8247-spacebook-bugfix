#!/usr/bin/env python3
"""生成 evidence/ 与关键补丁的 SHA-256 清单（docs/EVIDENCE_HASHES.txt），用于封存与核验证据未被改动。

用法：
    python scripts/hash_evidence.py
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = [
    *sorted((ROOT / "evidence").glob("*.txt")),
    *sorted((ROOT / "evidence").glob("*.json")),
    *sorted((ROOT / "evidence" / "ui").glob("*.png")),
    *sorted((ROOT / "evidence" / "ui-alt").glob("*.png")),
    ROOT / "task" / "reference_solution" / "solution.patch",
    ROOT / "task" / "reference_solution" / "variants" / "partial_solution.patch",
    ROOT / "task" / "reference_solution" / "variants" / "alt_solution.patch",
    ROOT / "docs" / "VERIFIER_REVIEW.md",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    lines = [
        "# 证据与关键补丁 SHA-256 清单（封存记录）",
        "",
        f"- 生成时间（UTC）：{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        "- 生成命令：`python scripts/hash_evidence.py`",
        "- 用途：独立复核与客户验收时可核对 `evidence/` 原始输出、截图、补丁与复核记录未被改动；",
        "  对应 Git 提交见仓库历史（`git log --oneline`），提交后可用 `git show <commit>:<path>` 复核。",
        "",
        "| 文件 | 字节数 | SHA-256 |",
        "| --- | --- | --- |",
    ]
    for path in TARGETS:
        if not path.exists():
            continue
        rel = path.relative_to(ROOT).as_posix()
        lines.append(f"| `{rel}` | {path.stat().st_size} | `{sha256(path)}` |")
    out = ROOT / "docs" / "EVIDENCE_HASHES.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out} ({len([t for t in TARGETS if t.exists()])} files hashed)")


if __name__ == "__main__":
    main()
