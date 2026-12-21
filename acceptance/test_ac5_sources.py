"""验收 5：附来源与授权说明；不含真实生产数据、有效凭证、个人隐私或无权对外交付的第三方内容。"""
from __future__ import annotations

import json
import re
from pathlib import Path

from accept_helpers import DOCS, REPO_ROOT, TASK_DIR, WORKSPACE

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", "ui", "ui-alt"}
SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS Access Key"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"github_pat_[A-Za-z0-9_]{20,}", "GitHub fine-grained token"),
    (r"sk-[A-Za-z0-9]{20,}", "OpenAI-style secret key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"(?i)(?:api[_-]?key|secret|passwd|password)\s*[:=]\s*[\"'][^\"']{8,}[\"']", "hardcoded credential assignment"),
    (r"Bearer\s+[A-Za-z0-9._\-]{16,}", "hardcoded bearer token"),
]
# 邮箱：本地部分必须以字母/数字开头（避免把补丁里的 `+@pytest.fixture` 这类装饰器误判为邮箱）
EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9][A-Za-z0-9._%+-]*@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z]{2,24})+"
)
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)[1-9]\d{5}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)")

FICTIONAL_CUSTOMER_NAMES = {
    "陈一诺（示例）",
    "星澜设计工作室",
    "青禾科技, 行政部",
    "周予安（示例）",
    "林知夏（示例）",
    '青禾"工作室"',
    "远山咨询（示例）",
    "星河传媒, 市场部",
}


def _text_files():
    roots = [TASK_DIR, REPO_ROOT / "verifier", REPO_ROOT / "acceptance", REPO_ROOT / "scripts", DOCS, REPO_ROOT / "README.md", REPO_ROOT / "LICENSE"]
    for root in roots:
        if root.is_file():
            yield root
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".db", ".pyc", ".zip", ".woff", ".ttf"}:
                continue
            yield path


def test_sources_and_license_statement_is_complete():
    path = DOCS / "SOURCES_AND_LICENSE.md"
    assert path.exists(), "缺少 docs/SOURCES_AND_LICENSE.md（来源与授权说明）"
    text = path.read_text(encoding="utf-8")
    assert len(text) > 1800, "来源与授权说明过短"
    for keyword in [
        "来源",
        "授权",
        "原创",
        "AI 模型训练",
        "评测",
        "改写",
        "再分发",
        "MIT",
        "FastAPI",
        "Uvicorn",
        "Pydantic",
        "SQLite",
        "pytest",
        "httpx",
        "Playwright",
        "Chromium",
        "虚构",
        "无真实生产数据",
        "证据",
    ]:
        assert keyword in text, f"来源与授权说明缺少：{keyword}"

    license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in license_text and "Copyright" in license_text
    # 授权范围覆盖 AI 训练与评测、允许改写加工（README 或 LICENSE/来源说明其一需明确）
    combined = text + "\n" + license_text + "\n" + (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "AI 模型训练" in combined and "改写" in combined
    # 数据来源可追溯：seed 生成脚本 + verifier fixture 生成脚本都在仓库内
    gen_seed = (WORKSPACE / "scripts" / "gen_seed.py").read_text(encoding="utf-8")
    assert "虚构" in gen_seed or "示例" in gen_seed
    gen_fixtures = (REPO_ROOT / "verifier" / "data" / "gen_fixtures.py").read_text(encoding="utf-8")
    assert "虚构" in gen_fixtures and "seed_api.json" in gen_fixtures
    assert (REPO_ROOT / "verifier" / "data" / "generators.py").exists()


def test_no_secrets_pii_or_production_data_in_deliverable():
    findings = []
    for path in _text_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = str(path.relative_to(REPO_ROOT))
        for pattern, label in SECRET_PATTERNS:
            if re.search(pattern, text):
                findings.append((rel, label))
        for match in EMAIL_RE.findall(text):
            # 允许文档中出现的示例占位域名（如 example.com）
            if not match.endswith(("example.com", "example.org", "example.net")):
                findings.append((rel, f"email:{match}"))
        for match in PHONE_RE.findall(text):
            findings.append((rel, f"phone:{match}"))
        for match in ID_CARD_RE.findall(text):
            findings.append((rel, f"idcard:{match}"))
    assert not findings, f"交付物中发现疑似凭证 / 个人信息 / 真实数据：{findings[:10]}"

    # 种子数据与 verifier fixture 的客户名全部来自虚构名单
    for data_path in [
        WORKSPACE / "data" / "seed.json",
        REPO_ROOT / "verifier" / "data" / "seed_api.json",
        REPO_ROOT / "verifier" / "data" / "seed_e2e.json",
    ]:
        payload = json.loads(data_path.read_text(encoding="utf-8"))
        names = {booking["customer_name"] for booking in payload["bookings"]}
        assert names <= FICTIONAL_CUSTOMER_NAMES, f"{data_path.name} 含非虚构客户名：{names - FICTIONAL_CUSTOMER_NAMES}"
        for space in payload["spaces"]:
            assert "（示例）" in space["name"] or space["name"].startswith(("静音工位", "会议室·"))
        for booking in payload["bookings"]:
            assert "@" not in booking["customer_name"] and not PHONE_RE.search(booking["customer_name"])

    # 仓库不含真实数据库、凭据文件、.env
    tracked_like = [
        p
        for p in REPO_ROOT.rglob("*")
        if p.is_file()
        and ".git" not in p.parts
        and "__pycache__" not in p.parts
        and p.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12"}
    ]
    assert not tracked_like, f"仓库不应包含数据库/私钥文件：{tracked_like}"
    for bad_name in [".env", "credentials.json", "secrets.json", "id_rsa"]:
        assert not list(REPO_ROOT.rglob(bad_name)), f"仓库不应包含 {bad_name}"
