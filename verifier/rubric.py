"""判分规则：按测试模块划分验收维度与权重（合计 100）。

- `resolved`（是否通过）：所有启用的必测项全部通过（failed=0、errors=0、skipped=0、且至少执行了 1 个用例）。
- `score`（0–100）：各维度按「通过用例数 / 该维度用例总数」加权求和；`--no-e2e` 时 E2E 维度不计入并重新归一化。
- E2E 是正式判分的必测项；仅在没有浏览器的环境（或快速自检）才使用 `--no-e2e`。
"""
from __future__ import annotations

CATEGORIES = [
    {
        "key": "timezone",
        "title": "时区与自然日归属",
        "weight": 12,
        "module": "test_acceptance_timezone",
    },
    {
        "key": "pagination",
        "title": "排序、筛选与分页",
        "weight": 10,
        "module": "test_acceptance_pagination",
    },
    {
        "key": "conflict",
        "title": "时段冲突与修改/取消",
        "weight": 12,
        "module": "test_acceptance_conflict",
    },
    {
        "key": "billing",
        "title": "拆段计费与 half-up 舍入",
        "weight": 12,
        "module": "test_acceptance_billing",
    },
    {
        "key": "report",
        "title": "月结汇总与缓存一致性",
        "weight": 14,
        "module": "test_acceptance_report",
    },
    {
        "key": "export",
        "title": "CSV 导出",
        "weight": 8,
        "module": "test_acceptance_export",
    },
    {
        "key": "validation",
        "title": "入参校验与错误码",
        "weight": 5,
        "module": "test_acceptance_validation",
    },
    {
        "key": "regression",
        "title": "既有功能回归",
        "weight": 5,
        "module": "test_regression_basic",
    },
    {
        "key": "property",
        "title": "独立 Oracle 属性对照",
        "weight": 8,
        "module": "test_property_oracle",
    },
    {
        "key": "performance",
        "title": "性能预算（3000 条）",
        "weight": 2,
        "module": "test_performance",
    },
    {
        "key": "ui",
        "title": "页面交互与跨时区展示（E2E）",
        "weight": 12,
        "module": "test_ui_e2e",
        "e2e": True,
    },
]


def module_stem(classname: str) -> str:
    """把 junit 的 classname（如 tests.test_acceptance_timezone）归一为模块名。"""
    if not classname:
        return ""
    parts = [part for part in classname.split(".") if part]
    for part in reversed(parts):
        if part.startswith("test_"):
            return part
    return parts[-1] if parts else classname


def category_for_module(stem: str):
    for category in CATEGORIES:
        if category["module"] == stem:
            return category
    return None


def build_report(test_outcomes: list[dict], *, e2e_enabled: bool = True) -> dict:
    """根据 junit 解析出的用例结果计算维度得分与总分。"""
    active_categories = [c for c in CATEGORIES if e2e_enabled or not c.get("e2e")]
    active_modules = {c["module"] for c in active_categories}
    active_weight = sum(c["weight"] for c in active_categories)

    per_category = {}
    for category in active_categories:
        per_category[category["key"]] = {
            "key": category["key"],
            "title": category["title"],
            "weight": category["weight"],
            "module": category["module"],
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "total": 0,
            "score": 0.0,
        }

    unknown = []
    for test in test_outcomes:
        stem = module_stem(test.get("classname", ""))
        category = category_for_module(stem)
        if category is None or stem not in active_modules:
            unknown.append(test)
            continue
        bucket = per_category[category["key"]]
        bucket["total"] += 1
        outcome = test["outcome"]
        if outcome == "passed":
            bucket["passed"] += 1
        elif outcome == "failed":
            bucket["failed"] += 1
        elif outcome == "error":
            bucket["errors"] += 1
        elif outcome == "skipped":
            bucket["skipped"] += 1

    total_weighted = 0.0
    for bucket in per_category.values():
        if bucket["total"] > 0:
            ratio = bucket["passed"] / bucket["total"]
            bucket["score"] = round(bucket["weight"] * ratio, 2)
            total_weighted += bucket["weight"] * ratio
        else:
            bucket["score"] = 0.0

    score = round(100.0 * total_weighted / active_weight, 2) if active_weight else 0.0
    passed_total = sum(b["passed"] for b in per_category.values())
    failed_total = sum(b["failed"] for b in per_category.values())
    errors_total = sum(b["errors"] for b in per_category.values())
    skipped_total = sum(b["skipped"] for b in per_category.values())
    executed = sum(b["total"] for b in per_category.values())

    resolved = (
        e2e_enabled
        and executed > 0
        and failed_total == 0
        and errors_total == 0
        and skipped_total == 0
    )
    if not e2e_enabled:
        # 快速模式（无浏览器）：启用维度全部通过即视为通过，但报告中明确标注 e2e_enabled=false
        resolved = executed > 0 and failed_total == 0 and errors_total == 0 and skipped_total == 0

    return {
        "resolved": resolved,
        "score": score,
        "max_score": 100.0,
        "e2e_enabled": e2e_enabled,
        "executed": executed,
        "passed": passed_total,
        "failed": failed_total,
        "errors": errors_total,
        "skipped": skipped_total,
        "categories": list(per_category.values()),
        "unknown_tests": unknown,
    }
