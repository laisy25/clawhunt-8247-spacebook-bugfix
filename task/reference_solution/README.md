# 参考解（Reference Solution）

本目录给出「云栖空间 · 预约与结算台」缺陷修复的参考实现：初始 workspace → 修复后 workspace 的完整补丁、7 个修复后文件与根因说明。

> 参考解不是唯一正确解。verifier 完全黑盒（只通过 HTTP / CSV / 无头浏览器观察行为），
> 独立工程师在**不参考本目录与 verifier** 的前提下完成的盲解实现同样通过全部 53 个用例（见 `variants/alt_solution.patch` 与 `docs/VERIFIER_REVIEW.md`）。

## 1. 应用参考解

```bash
# 在初始 workspace 的副本上应用（-p1；建议关闭 core.autocrlf 避免行尾变化）
cp -r task/workspace /tmp/spacebook-fixed
cd /tmp/spacebook-fixed
git -c core.autocrlf=false apply -p1 --whitespace=nowarn ../../task/reference_solution/solution.patch
python -m pytest             # 6 passed（既有基础用例保持通过；pytest.ini 已带 -q）
python run.py                # 启动修复后的服务
```

或者直接用 verifier 的一键方式（复制提交 + 应用补丁 + 判分）：

```bash
python verifier/run_verifier.py --workspace task/workspace --patch task/reference_solution/solution.patch
# → 53 passed；resolved=true；score=100.0
```

## 2. 根因清单（初始实现 → 修复）

初始项目并非「一个错字」：缺陷分布在 **前端格式化 / 请求参数 / HTTP 校验 / 服务层编排 / SQL 查询 / 计费与聚合 / 缓存 / CSV 写出** 多个层次，且同一批根因产生多组表面症状。

| # | 根因（初始实现） | 位置 | 修复 |
| --- | --- | --- | --- |
| R1 | `parse_instant` 先去掉 tzinfo 再当作 UTC：`+08:00` 入参被整体平移 8 小时；同时接受无时区（naive）与秒不为 0 的时间 | `app/timeutil.py` | 必须带时区偏移；秒/微秒必须为 0；`astimezone(UTC)` 归一；新增 `split_local_days` 按运营时区零点拆段 |
| R2 | 计费按整笔预约 `round(minutes * rate / 60)`：未按自然日拆段，且使用浮点 + 银行家舍入（如 15 分钟 1212.5→1212） | `app/pricing.py` | 逐段整数 half-up：`(minutes * rate + 30) // 60`，预约金额 = 各段之和 |
| R3 | 列表 SQL `ORDER BY id`；日期筛选在分页之后对结果做 `start_at[:10] == date`（UTC 开始日期）过滤；`total`/`pages` 用未过滤条件计算 → 排序错、筛选错、翻页漏项、total 不自洽 | `app/repository.py`、`app/services.py` | 日期筛选按运营时区自然日「有交集」：`start_at < day_end_utc AND end_at > day_start_utc` 下推 SQL；`ORDER BY start_at, id`；count 与 page 使用同一 WHERE；先筛选再分页 |
| R4 | 冲突判定 `start_at >= new_start AND start_at <= new_end`：只检查已有预约的开始时间是否落在新区间内 → 嵌套/被包含/部分相交漏判；首尾相接误判；不过滤 `cancelled`；`PATCH` 不排除自身；允许修改已取消预约 | `app/repository.py`、`app/services.py` | 半开区间交集 `start_at < new_end AND end_at > new_start`；仅 `confirmed`；`PATCH` 传 `exclude_id`；已取消 → 409 `BOOKING_CANCELLED` |
| R5 | 月结按 UTC 开始月份筛选并把整笔金额挂到 UTC 开始日；不拆段；缓存 `(db_path, month)` 在新增/修改/取消后不失效 | `app/services.py` | 取与自然月有交集的预约 → 按自然日拆段 → 仅计落在该月的段；`booking_count` 取不同预约数；写操作 `invalidate_report_cache()` |
| R6 | 导出忽略 `status`、按 UTC 日期过滤、时间直接截 UTC 串、手拼 CSV 不转义（逗号/引号错列）、按 id 排序 | `app/services.py` | 复用列表筛选语义（`date` 交集 / `status` / `space_id`）；不分页全量；`csv.writer` 标准转义；`start_local`/`end_local` 按 UTC+8；`(start_at, id)` 排序 |
| R7 | 校验缺失：时长无 30–10080 分钟限制、客户名不校验、未知空间直接入库（后续 500）、`date/month/page/page_size/status` 非法时 500 或放行 | `app/services.py`、`app/timeutil.py` | 统一 404/409/422 与错误码（`SPACE_NOT_FOUND`/`BOOKING_NOT_FOUND`/`SLOT_CONFLICT`/`BOOKING_CANCELLED`/`VALIDATION_ERROR`） |
| R8 | 前端用 `new Date(iso).toISOString()` 展示 UTC 时间；日期筛选把 `YYYY-MM-DD` 再经浏览器本地时区转 UTC（东八区 → 整体前一天）；`datetime-local` 用 `new Date(value)` 解释（非东八区浏览器偏移 8 小时）；写操作后不刷新月结；错误只显示「请求失败（HTTP 409）」 | `frontend/format.js`、`frontend/api.js`、`frontend/app.js` | 展示与输入统一按 UTC+8（显式偏移）；日期筛选直接传自然日；`datetime-local` → `+08:00` ISO；新建/取消后同时刷新列表与月结；从 `detail.message` 取业务错误（冲突提示含「冲突」） |

## 3. 修复后文件（`fixed_files/` 与本补丁一致的 7 个文件）

| 文件 | 变更摘要 |
| --- | --- |
| `app/timeutil.py` | 严格时间解析（时区/整分钟）、`split_local_days`、健壮的日期/月份解析 |
| `app/pricing.py` | `segment_amount_cents`（整数 half-up）与分段求和 |
| `app/repository.py` | 日期区间重叠过滤、`(start_at, id)` 排序、冲突交集 + `confirmed` + `exclude_id` |
| `app/services.py` | 校验与错误码、列表/月结/导出重写、缓存失效、CSV 标准写出 |
| `frontend/format.js` | UTC+8 显式格式化与 `datetime-local` → `+08:00` |
| `frontend/api.js` | 解析 `detail.message` / `detail.code`，422 列表给出可读提示 |
| `frontend/app.js` | 日期筛选直传、写后刷新列表与月结 |

其余文件（`app/api.py`、`app/db.py`、`app/schemas.py`、`app/main.py`、`frontend/index.html` 等）与初始 workspace 完全一致，未改动公开接口、启动方式与页面锚点。

## 4. 关键设计说明

1. **时区只在一处定义**：`app/config.py` 的 `BUSINESS_TZ = UTC+8`；入库一律 UTC 文本（可字典序比较），自然日/自然月边界由 `local_day_bounds_utc` / `local_month_bounds_utc` 换算成 UTC 区间后在 SQL 中比较。前端独立维护同一偏移（`BUSINESS_OFFSET_MINUTES = 480`），不依赖浏览器时区。
2. **计费全程整数**：`(minutes * rate + 30) // 60` 对正整数即 half-up；避免 `round()`（银行家舍入）与浮点误差；拆段在 `split_local_days` 中完成，预约金额、日汇总、空间汇总、导出金额共用同一函数，保证口径一致。
3. **写操作与冲突检查在同一事务**：`BEGIN IMMEDIATE` 内完成冲突查询 + 插入/更新，避免并发下同空间重复预订（SQLite 写锁串行化）。
4. **缓存与一致性**：月结缓存键为 `(db_path, month)`；创建、修改、取消成功后清空缓存（参考解选择全清，简单可靠；也可改为版本号 / 不缓存，替代实现即采用不缓存 + 每次重算并通过全部用例）。
5. **导出复用筛选**：`export_bookings_csv` 与列表共用 `_parse_filters` 和 repository 的 `iter_bookings`，从结构上避免两套筛选逻辑漂移。
6. **错误契约**：`ApiError` 统一渲染为 `{"detail": {"code", "message"}}`；`409 SLOT_CONFLICT` 的 message 含「冲突」，前端原样展示。

## 5. 变体

| 文件 | 说明 |
| --- | --- |
| `solution.patch` | 初始 workspace → 参考解（7 个文件） |
| `variants/partial_solution.patch` | 部分修复：只修前端展示/筛选/错误提示 + 列表排序，后端语义与导出/校验/缓存未修 → verifier 判为未通过（验证「不完整实现不能通过」） |
| `variants/alt_solution.patch` | 替代正确实现：由未接触参考解/verifier 的独立工程师仅依据 `TASK.md` + 文档盲解完成（最终代码；仅清理其调试脚本/临时目录，README 同步为初始版本；保留其自写的 `tests/test_regression.py`）——不同写法（`split_day_segments` 三元组拆段、正则校验、不缓存月结、前端输出 UTC `Z` 等），另改 `app/db.py`/`app/api.py` → verifier 判为 53/53 全部通过（验证「不同正确实现都能通过」） |

## 6. 复跑验证

```bash
# 参考解全量通过（含 E2E）
python scripts/run_evidence.py --only reference
# 初始 / 空提交 / 部分修复 / 替代实现 的原始输出与 JSON 在 evidence/
python scripts/run_evidence.py
```
