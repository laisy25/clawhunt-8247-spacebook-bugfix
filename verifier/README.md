# Verifier —— 「云栖空间 · 预约与结算台」缺陷修复判分器

> 面向 ClawHunt #8247。输入一份**修复后的 workspace 提交**，通过黑盒方式（HTTP + CSV + 无头浏览器）判断是否
> 满足 `task/workspace/docs/BUSINESS_RULES.md` 与 `docs/API.md` 的全部口径；输出逐用例结果、维度得分与 `resolved`。

## 1. 判分原则

- **行为判分，不绑定实现**：verifier 不 import 被测代码、不检查内部函数名/SQL 写法/文件结构；只通过
  ① 启动被测提交的 `python run.py`（独立临时 DB + verifier 自有种子）、② HTTP 接口与 CSV、③ 真实 Chromium 页面交互来观察行为。
- **独立 oracle**：`oracle.py` 只依据文档口径重新实现了一套参考模型（逐日枚举求交集、整数 half-up、独立聚合/导出），
  用来对随机化 fixture 做逐项对照；不与被测实现共享任何代码。
- **黑盒启动**：每个测试模块用独立端口、独立 `APP_DB_PATH`、独立 `APP_SEED_FILE` 启动被测服务；模块内用例共享服务、模块间完全隔离。
- **反规避**：
  1. **verifier 自有 fixture**：`seed_api.json`（24 条，与演示数据同构、独立存放；静态 API 用例基于它，不读取 workspace 文件）与 `seed_e2e.json`（18 条，id 与时间顺序故意错位，与演示数据**完全不同**；E2E 用）；
  2. `property_seed`（50 条）与 `perf_seed`（3000 条）在**运行时**由固定随机种子生成，不落盘；覆盖跨月、跨零点、月首凌晨、半分钟进位、取消、并列开始时间、含逗号/引号客户名；
  3. 多个用例**动态新建/修改/取消**并断言（时区换算、跨零点、冲突、缓存失效、E2E 新建/取消）；
  4. 性能用例同时校验结果与 oracle 一致，防止「返回空/缓存假数据」的伪优化；
  5. 不依赖 workspace 的 `tests/`（解题者改/删现有测试不影响判分）；既有功能回归由 verifier 自己重测。

> **关于「写死演示答案」**：`seed_api` 与演示数据同构，因此静态 API 用例可能被演示答案硬编码满足；但 property（随机 50 条）、performance（3000 条 + oracle 对照）、E2E（`seed_e2e` 报表/交互）与动态写入用例都会拦下。独立复核实测「参考解 + 写死演示月结」= 44/46、`resolved=false`（仅 property/performance 失败，E2E 逻辑上也会失败）；「只修后端」= 47/53、`resolved=false`（6 条 E2E 失败）。
- **多解兼容**：参考解与独立盲解实现（`task/reference_solution/variants/alt_solution.patch`）在写法明显不同的情况下都拿到 53/53；见 `docs/VERIFIER_REVIEW.md`。

## 2. 安装

```bash
# 在仓库根目录
python -m pip install -r verifier/requirements.txt
python -m playwright install chromium        # 仅 E2E 需要（首次会下载浏览器）
```

> 运行环境还需能执行 `task/workspace/requirements.txt` 中的依赖（fastapi / uvicorn / pydantic）。
> 本机实测：Python 3.14.0、fastapi 0.141.1、uvicorn 0.34.0、pydantic 2.13.5、pytest 9.2.0、httpx 0.28.1、playwright 1.62.0
> （`playwright install chromium` 安装的 Chromium 版本随 playwright 包锁定；本机为 `chromium-1234`，无头运行，无需显示器）。
>
> **E2E 与正式判分**：正式判分（不带 `--no-e2e`）必须能够启动 Chromium；若缺少浏览器，E2E 用例会失败/报错
> 并导致 `resolved=false`（不会静默跳过）。`--no-e2e` 仅是无浏览器环境的快速自检/调试开关，报告中
> `e2e_enabled=false`、E2E 维度不计入并重新归一化——**它不产出正式判分结论**，不能把 `--no-e2e` 的通过当作通过。

## 3. 运行

```bash
# 对任意提交目录判分（正式判分：包含 E2E）
python verifier/run_verifier.py --workspace <提交目录> --json report.json

# 对「初始 workspace + 补丁」判分（参考解 / 变体）
python verifier/run_verifier.py --workspace task/workspace --patch task/reference_solution/solution.patch --json report.json

# 快速自检（无浏览器环境）：跳过 E2E（不用于正式判分）
python verifier/run_verifier.py --workspace <提交目录> --no-e2e
```

| 参数 | 说明 |
| --- | --- |
| `--workspace` | 提交目录（修复后的 workspace；须含 `run.py`、`app/`、`frontend/`） |
| `--patch` | 可选：在提交副本上 `git apply -p1` 应用补丁（不修改原提交目录） |
| `--json` | 判分报告 JSON 输出路径 |
| `--artifact-dir` | 截图等产物目录（E2E 会保存 `ui_report_2026-12.png`） |
| `--no-e2e` | 跳过 E2E 维度（权重 12 不计入并重新归一化；报告 `e2e_enabled=false`） |
| `--keep-tmp` | 保留临时提交副本用于排查 |
| `--timeout` | pytest 超时秒数（默认 900） |

退出码：`0` = `resolved=true`；`1` = 未通过或提交不可判分。JSON 报告含 `resolved / score / executed / passed / failed / errors / skipped / categories / tests / reason / duration_s`。

**变体判定口径（为什么 13/53、47/53、44/46 都算未通过）**：`resolved` 是二值判定——正式模式下 53 个必测用例**任意一个**失败/报错/跳过即 `resolved=false`（exit 1），`score` 只是按维度加权的部分分（0–100，供诊断/排序参考，不代表通过）。因此：部分修复 13/53、只修后端 47/53（6 条 E2E 失败）、写死演示月结 44/46（property/perf 失败）、初始状态 10/53、空提交不可判分，全部判为未通过；只有参考解与独立盲解（各 53/53）判为通过。复核实测数字见 `docs/VERIFIER_REVIEW.md`。

## 4. 判分规则（`rubric.py`）

- **resolved（通过）**：正式模式下，11 个维度共 53 个必测用例**全部通过**（failed=0、errors=0、skipped=0、且 E2E 启用）。任何一项失败即未通过——不完整实现、只改一端、硬编码、规避测试都无法通过。
- **score（0–100）**：各维度按 `weight × 通过数/总数` 加权求和；`--no-e2e` 时 E2E 维度不计入并重新归一化（该分数仅作快速诊断）。
- 维度权重与方法：

| 维度 | 权重 | 用例文件 | 用例数 | 方法 |
| --- | --- | --- | --- | --- |
| 时区与自然日归属 | 12 | `test_acceptance_timezone.py` | 4 | 运营时区交集筛选、`+08:00`/`Z` 归一、跨零点、UTC 日期陷阱 |
| 排序、筛选与分页 | 10 | `test_acceptance_pagination.py` | 5 | `(start_at,id)` 排序与并列、先筛选后分页、`total/pages` 自洽、组合筛选 |
| 时段冲突与修改/取消 | 12 | `test_acceptance_conflict.py` | 8 | 嵌套/包含/相邻/取消/跨空间、PATCH 排除自身与重叠、已取消不可改 |
| 拆段计费与 half-up 舍入 | 12 | `test_acceptance_billing.py` | 5 | 全量金额、39/75 分钟 half-up、3+27 与 15+15 拆段、跨月拆段、同日长时段 |
| 月结汇总与缓存一致性 | 14 | `test_acceptance_report.py` | 5 | 12 月/1 月精确总额与明细、空月、内部自洽、写入后缓存失效 |
| CSV 导出 | 8 | `test_acceptance_export.py` | 4 | 全量、本地时间、交集筛选、状态/空间筛选、逗号/引号转义 |
| 入参校验与错误码 | 5 | `test_acceptance_validation.py` | 5 | naive/秒/时长/名称/未知资源/非法查询参数 |
| 既有功能回归 | 5 | `test_regression_basic.py` | 4 | 健康检查、空间、创建/改名/取消/幂等、状态过滤、静态页与导出表头 |
| 独立 Oracle 属性对照 | 8 | `test_property_oracle.py` | 5 | 50 条随机 fixture 的逐行/列表/分页/月结/导出对照；动态写入对照 |
| 性能预算（3000 条） | 2 | `test_performance.py` | 1 | 月结冷/热、导出、筛选列表耗时上限 + 结果与 oracle 一致 |
| 页面交互与跨时区展示（E2E） | 12 | `test_ui_e2e.py` | 7 | 上海/洛杉矶两种浏览器时区下的展示与筛选、排序翻页、月结、跨零点新建、冲突提示、取消后刷新；截图留档 |

性能阈值（参考解实测约 0.05–0.3s，留约 10 倍余量）：月结首次 < 3.0s、重复查询 < 1.5s、导出 < 3.0s、筛选列表 < 1.5s（3000 条预约）。

## 5. 用例覆盖对照（现场反馈 → 用例）

| 现场反馈 | 主要用例 |
| --- | --- |
| 月结总额/按日/按空间不对、跨零点整笔挂开始日、跨月未拆分、1 月 1 日凌晨进 12 月、取消混入、缓存不更新 | `test_december_2026_report_exact_totals`、`test_january_2027_report_attributes_cross_year_segments`、`test_empty_and_cancelled_only_months`、`test_report_internal_consistency`、`test_report_reflects_writes_immediately`、`test_cross_month_booking_splits_amount_and_report_attribution`、`test_report_matches_oracle_for_months` |
| 15/75 分钟 half-up、跨天拆段差额 | `test_half_up_rounding_not_bankers_or_float`、`test_segment_level_rounding_for_cross_midnight`、`test_all_seed_booking_amounts` |
| 日期筛选错位、跨天/凌晨归属、翻页漏项、排序错、total 不自洽 | `test_date_filter_matches_business_local_day_not_utc`、`test_early_morning_local_booking_is_not_attributed_to_previous_utc_day`、`test_cross_midnight_booking_belongs_to_both_local_days`、`test_list_order_matches_start_time_then_id`、`test_pagination_pages_partition_the_sorted_list`、`test_date_filter_is_applied_before_pagination_and_total`、`test_status_and_space_filters_combine_with_date`、`test_list_filters_and_pagination_match_oracle` |
| 冲突：嵌套可订、相邻误判、取消仍占位、改自身冲突、改到重叠能保存、已取消可改 | `test_nested_booking_is_rejected`、`test_containing_booking_is_rejected`、`test_adjacent_bookings_are_allowed`、`test_cancelled_booking_does_not_block_the_slot`、`test_other_space_does_not_conflict`、`test_patch_excludes_self_and_checks_new_overlap`、`test_patch_allows_adjacent_but_rejects_overlap`、`test_patch_cancelled_booking_is_rejected` |
| 导出 UTC 时间、状态不生效、列错位、条数少、顺序错 | `test_full_export_matches_oracle_and_is_not_truncated`、`test_export_date_filter_uses_overlap_semantics`、`test_export_status_and_space_filters`、`test_csv_quoting_roundtrips_special_customer_names`、`test_export_matches_oracle` |
| 非法入参能写入、非法查询 500、未知资源 500 | `test_naive_and_badly_formatted_datetimes_are_rejected`、`test_duration_bounds_are_enforced`、`test_customer_name_validation_and_trim`、`test_unknown_resources_return_404`、`test_invalid_query_parameters_return_422` |
| 页面显示 UTC、洛杉矶时区新建偏移、日期筛选错一天、写后不刷新、冲突提示看不到「冲突」 | `test_ui_display_and_date_filter_independent_of_browser_timezone[Asia/Shanghai|America/Los_Angeles]`、`test_ui_pagination_order_and_controls`、`test_ui_monthly_report_matches_oracle`、`test_ui_create_cross_midnight_in_foreign_timezone_and_refresh_report`、`test_ui_conflict_message_and_no_booking_created`、`test_ui_cancel_booking_refreshes_list_and_report` |
| 既有功能保留 | `test_regression_basic.py` 全部 4 条 |

## 6. fixture 与数据

| 文件 | 说明 |
| --- | --- |
| `data/gen_fixtures.py` | 生成 `seed_api.json`（24 条：时区/跨天/跨月/并列/取消/特殊客户名）与 `seed_e2e.json`（18 条，id 与时间顺序错位） |
| `data/generators.py` | 运行时生成 `property_seed`（50 条，固定种子 8247）与 `perf_seed`（3000 条）；含边界预约 |
| `data/seed_api.json` / `seed_e2e.json` | 已提交的静态 fixture；`seed_api` 与演示数据同构但由 verifier 自有副本提供（不读 workspace 文件），`seed_e2e` 与演示数据不同 |
| `oracle.py` | 独立参考模型（不 import 被测实现） |
| `conftest.py` | 子进程启动被测服务、独立 DB/seed、Playwright 浏览器夹具 |
| `helpers.py` | 金额解析、截图、通用断言辅助 |

## 7. 实跑证据（`evidence/`）

| 变体 | 原始输出 | JSON | 结果 |
| --- | --- | --- | --- |
| 参考解 | `reference_pass.txt` | `reference_pass.json` | 53 passed；resolved=true；score=100.0 |
| 初始状态（未修复） | `initial_fail.txt` | `initial_fail.json` | 10 passed / 43 failed；resolved=false；score=17.0 |
| 空提交（空目录） | `empty_fail.txt` | `empty_fail.json` | 提交不可判分（`submission_incomplete`）；resolved=false |
| 部分修复 | `partial_fail.txt` | `partial_fail.json` | 见文件；resolved=false |
| 替代实现（独立盲解） | `alt_pass.txt` | `alt_pass.json` | 53 passed；resolved=true；score=100.0 |
| 页面截图 | `ui/ui_report_2026-12.png`、`ui-alt/` | — | E2E 留档 |

生成方式：`python scripts/run_evidence.py`（每个变体独立进程运行 verifier，原样保存 stdout+stderr）。

## 8. 独立复核

`docs/VERIFIER_REVIEW.md` 记录了独立复核工程师（未参与出题、参考解与 verifier 实现）的复核范围、方法、实跑矩阵、
发现的与处置结果（`未处置：0`），以及对反规避与多解兼容性的验证。

## 9. 已知限制与不含

- **不做并发压测**：SQLite 写事务（`BEGIN IMMEDIATE`）与冲突检查并发语义由参考解实现说明覆盖，verifier 不做高并发竞态压测（结果可能受调度影响，不适合作为稳定判据）。
- **视觉检查为交互级**：E2E 断言 DOM 文本、可见性、交互与数据一致性，并保存整页截图留档；不做像素级视觉回归/多浏览器矩阵（仅 Chromium）。
- **性能阈值与环境相关**：3000 条规模、阈值留约 10 倍余量；若评测机明显慢于本机（本机参考解 < 0.3s），可相应放宽 `test_performance.py` 顶部常量，不影响正确性判分。
- **浏览器依赖**：E2E 需 `playwright install chromium`；无浏览器环境只能用 `--no-e2e` 做快速自检，不视为正式通过。
- **不验收**：登录鉴权、邮件通知、真实支付、多租户隔离、时区可配置化（本单固定 UTC+8）、UI 美化。
