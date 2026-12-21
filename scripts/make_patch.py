#!/usr/bin/env python3
"""生成「初始 workspace → 修复后」的 unified diff（可用 `git apply -p1` 应用）。

用法：
    python scripts/make_patch.py --workspace task/workspace --overlay task/reference_solution/fixed_files --out task/reference_solution/solution.patch
    python scripts/make_patch.py --workspace task/workspace --overlay <variant_dir> --out <variant.patch>
    python scripts/make_patch.py --workspace task/workspace --overlay <full_fixed_dir> --out <patch> --full

说明：
- overlay 模式：只把 overlay 里出现的文件覆盖到 workspace 副本上，再对发生变化的文件出 diff；
- full 模式：overlay 是完整的修复后 workspace，逐文件对比。
- 输出统一使用 `a/<相对路径>`、`b/<相对路径>` 前缀，配合 `git apply -p1`（或 patch -p1）。
"""
from __future__ import annotations

import argparse
import difflib
import filecmp
import shutil
import tempfile
from pathlib import Path

SKIP_NAMES = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".db", ".db-journal", ".db-wal", ".db-shm"}


def iter_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_NAMES for part in path.parts):
            continue
        if path.suffix in SKIP_SUFFIXES:
            continue
        files.append(path)
    return files


def make_patch(workspace: Path, overlay: Path, *, full: bool) -> tuple[str, list[str]]:
    tmp = Path(tempfile.mkdtemp(prefix="patch-build-"))
    try:
        merged = tmp / "merged"
        shutil.copytree(workspace, merged)
        if full:
            for rel in [p.relative_to(overlay) for p in iter_files(overlay)]:
                target = merged / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(overlay / rel, target)
        else:
            for path in iter_files(overlay):
                rel = path.relative_to(overlay)
                target = merged / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)

        changed: list[str] = []
        chunks: list[str] = []
        for rel_path in [p.relative_to(merged) for p in iter_files(merged)]:
            base = workspace / rel_path
            new = merged / rel_path
            if base.exists() and filecmp.cmp(base, new, shallow=False):
                continue
            old_lines = base.read_text(encoding="utf-8").splitlines(keepends=True) if base.exists() else []
            new_lines = new.read_text(encoding="utf-8").splitlines(keepends=True)
            if not old_lines and not new.exists():
                continue
            rel = rel_path.as_posix()
            diff = list(
                difflib.unified_diff(
                    old_lines,
                    new_lines,
                    fromfile=f"a/{rel}" if base.exists() else "/dev/null",
                    tofile=f"b/{rel}",
                    n=3,
                )
            )
            if not diff:
                continue
            changed.append(rel)
            chunks.append(f"diff --git a/{rel} b/{rel}\n")
            if not base.exists():
                chunks.append("new file mode 100644\n")
            chunks.append("".join(diff))
            if not chunks[-1].endswith("\n"):
                chunks.append("\n")
        # 删除的文件（full 模式下 workspace 有而 overlay 没有的）——本交付不涉及，忽略。
        return "".join(chunks), changed
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--overlay", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--full", action="store_true", help="overlay 视为完整修复后 workspace")
    args = parser.parse_args()

    workspace = Path(args.workspace).resolve()
    overlay = Path(args.overlay).resolve()
    patch, changed = make_patch(workspace, overlay, full=args.full)
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(patch, encoding="utf-8", newline="\n")
    print(f"wrote {out} ({len(patch)} chars, {len(changed)} files changed)")
    for rel in changed:
        print("  -", rel)


if __name__ == "__main__":
    main()
