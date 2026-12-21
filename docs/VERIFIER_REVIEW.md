# 独立复核记录（ClawHunt #8247）

- **复核人**：`reviewer-8247（独立复核工程师 · 独立子智能体）`
- **复核日期**：2026-12-21（第一轮复核 20:33–20:55；整改后复核 20:52–20:58，Asia/Shanghai）
- **复核对象**：`deliveries/clawhunt-8247/`（题面 `task/TASK.md`、初始 workspace、参考解、变体、verifier、acceptance、evidence、文档）
- **独立性声明**：复核人未参与出题、初始项目、参考解、变体与 verifier 的设计和实现；只在复核阶段接触交付物。复核写入仅限 `docs/VERIFIER_REVIEW.md`；临时副本、对抗性提交、自跑输出均放在 `clawhunt-mcp/tmp/build-8247/review-8247/`，未改动 `verifier/`、`task/`、`evidence/`、`README.md` 与 `docs/SOURCES_AND_LICENSE.md`。本轮为按作者整改清单进行的**整改后复核**，仍只写本文件。

## 1. 复核范围与方法

1. **规范与用例逐条对照**：通读 `task/TASK.md`、`task/workspace/docs/BUSINESS_RULES.md`、`docs/API.md`，再读 `verifier/run_verifier.py`、`conftest.py`、`oracle.py`、`rubric.py`、`helpers.py`、`data/generators.py` 与全部 11 个 `verifier/tests/test_*.py`，核对断言是否只依赖文档写明的契约（路由、字段、状态码、错误码、排序/分页/计费/时区/导出/页面锚点与文本），是否绑定内部实现（函数名、SQL、文件结构），是否存在文档未定义却被要求的行为。
2. **独立实跑（不采信 evidence 结论）**：在交付仓根目录用 `python verifier/run_verifier.py` 重跑参考解、初始状态、空提交、部分修复、替代实现五个变体，并记录本机实际数字；输出写入临时目录（`ref_full.*`、`initial_full.*`、`empty.*`、`partial_noe2e.*`、`alt_full.*`）。整改后复跑 `alt`（`alt_full_after.*`）、全量 `acceptance`（`acceptance_after.txt`）与 `alt` 工作副本自带测试。
3. **反规避/规避尝试**：在临时副本构造两个对抗提交——（A）只修后端、前端保持初始（参考解后端 4 文件覆盖到初始 workspace）；（B）参考解 + 把 2026-12/2027-01 月结写死为演示数据答案——分别跑 verifier，确认不能通过。
4. **多解性与公平性**：对比参考解（7 文件）与 `alt_solution.patch`（整改后为盲解最终代码，10 文件、含 `app/db.py`、`app/api.py`、自带 `tests/test_regression.py`）的实现差异；检查盲解工作副本（`clawhunt-mcp/tmp/build-8247/independent-solution/workspace`）是否接触过参考解/verifier；核对交付 alt 与盲解原件的差异。
5. **交付完整性与合规**：检查 5 条客户验收对应物、`evidence/` 原始输出与 JSON 是否齐全真实、`docs/SOURCES_AND_LICENSE.md` 的来源/许可/AI 训练评测授权/虚构数据声明、敏感信息扫描、README/evidence 数字一致性，运行 `acceptance/` 交付物级验收，并核对 `docs/EVIDENCE_HASHES.txt`（由作者生成，封存 evidence、补丁、截图与本记录）。

## 2. 实跑矩阵

| 变体 | 命令要点（REPO 根目录，2026-12-21 实跑） | 实际结果 | 与 `evidence/` 是否一致 |
| --- | --- | --- | --- |
| 参考解 | `--workspace task/workspace --patch task/reference_solution/solution.patch`（全量含 E2E） | **53 passed / 0 failed / 0 error / 0 skipped**；`resolved=true`；score **100.0**；E2E 启用；37.12s（pytest 35.64s） | 一致（evidence：53 passed、100.0、36.51s） |
| 初始状态 | `--workspace task/workspace`（全量） | **10 passed / 43 failed**；`resolved=false`；score **17.0**；E2E 启用；83.97s | 一致（evidence：10/53、17.0、84.29s） |
| 空提交 | `--workspace task/empty_submission` | 不可判分：`submission_incomplete`（缺 `run.py`/`app`/`frontend`）；`resolved=false`；score 0.0；exit 1 | 一致（evidence 同结论） |
| 部分修复 | `--workspace task/workspace --patch task/reference_solution/variants/partial_solution.patch --no-e2e` | **13 passed / 33 failed**（46 个启用用例）；`resolved=false`；score 26.14；E2E 未启用 | 与 evidence 一致（evidence 全量：13 passed / 40 failed、score 23.0；非 E2E 通过数同为 13，E2E 7 条全失败） |
| 替代实现（整改后复跑） | `--workspace task/workspace --patch task/reference_solution/variants/alt_solution.patch`（全量含 E2E） | **53 passed / 0 failed / 0 error / 0 skipped**；`resolved=true`；score **100.0**；E2E 启用；32.29s（pytest 30.87s） | 一致（整改后 evidence：53 passed、100.0、34.84s / pytest 33.54s；整改前首轮为 53 passed、100.0、38.83s） |
| 对抗 A：只修后端 | 初始 workspace + 参考解后端 4 文件；全量 | **47 passed / 6 failed**；`resolved=false`；score 89.71；46 个非 E2E 全过，7 条 E2E 中 6 条失败（UTC 展示、日期筛选、跨时区新建、冲突提示、取消刷新等） | 新增对抗，无对应 evidence |
| 对抗 B：写死演示月结 | 参考解 + 2026-12/2027-01 月结硬编码；`--no-e2e` | **44 passed / 2 failed**；`resolved=false`；score 95.91；仅 `test_report_matches_oracle_for_months`（2026-12）与 `test_performance` 失败；E2E 未跑（按用例逻辑，E2E 的 2026-12 月结对照与 2027-01 新建刷新也会失败） | 新增对抗，无对应 evidence |
| 交付物级验收（整改后） | `python -m pytest acceptance -v` | **12 passed / 0 failed**；130.09s（本机复跑） | 一致（`evidence/tests.txt` 记录作者实跑 **12 passed in 121.64s**） |
| alt 工作副本自带测试 | `python -m pytest`（`task/workspace` + `alt_solution.patch`） | **23 passed**（6 条既有 + 17 条盲解自写，3.13s） | 新增核验（作者称 23 项通过，实为合计 23：`tests/test_regression.py` 13 个函数/17 项） |

补充：`evidence/*.txt` 均为 UTF-8、内容自洽，`evidence/*.json` 的 `resolved/score/executed/passed/failed` 与 `.txt` 末段摘要一致；`evidence/ui/ui_report_2026-12.png` 有效（1440×1434，>20KB）。`docs/EVIDENCE_HASHES.txt` 的 17 条 SHA-256 与当前文件逐一核对 **17/17 一致**（含 evidence、补丁、截图与更新前的本记录；本轮更新本记录后需作者重新生成）。本机实跑数字与 `verifier/README.md` 第 7 节、根 `README.md` 第 3 节一致，**无需修改 README 中的 53/100.0、10/53/17.0、13/53/23.0 等数字**。

## 3. 覆盖与公平性结论

- **规范—用例对照**：11 个维度 53 条用例覆盖功能/回归/正确性/性能/视觉交互，与 `TASK.md` 第 4 节权重（12/10/12/12/14/8/5/5/8/2/12）完全对应。逐条检查后，API 断言均能落到 `API.md` 的字段、状态码与错误码（`SLOT_CONFLICT`/`BOOKING_CANCELLED`/`SPACE_NOT_FOUND`/`BOOKING_NOT_FOUND`/`VALIDATION_ERROR`）、`BUSINESS_RULES.md` 的时区/拆段 half-up/半开区间/交集筛选/排序分页/月结口径/CSV 表头与转义，以及第 9 节页面锚点与文本约定；**未发现断言文档未定义的行为、未发现对内部函数/SQL/文件结构的绑定**。参考解与独立实现都符合文档（53/53 实跑佐证）。
- **黑盒性**：verifier 不 import 被测包（`oracle.py` 与所有 `tests/` 均无 `from app`/`import app`），不读 workspace 的演示种子文件，不依赖 workspace 的 `tests/`；`conftest.py` 以 `subprocess.Popen([sys.executable, "run.py"])` 启动提交，每模块独立临时 DB/seed/端口；oracle 用逐日枚举求交集 + 整数 half-up，与参考解（游标推进）写法独立，且被测实现不可能访问 oracle。
- **顺序与状态**：模块级服务共享，模块内首条静态用例依赖初始 seed（如 billing 全量金额、pagination `FULL_ORDER`、report 12/1 月），后续动态写入集中在其它日期/月份；`run_verifier.py` 固定 `-p no:randomly`。未发现顺序脆弱，但单模块乱序运行个别用例存在理论误报风险（低）。
- **多解性**：参考解改 7 文件（`timeutil/pricing/repository/services` + `frontend/{api,app,format}.js`），用缓存 + 游标拆段；整改后的 `alt` 是盲解最终代码，改 10 文件，另有 `app/db.py`（种子时间宽松归一化）、`app/api.py`、`frontend` 不同格式化策略、**不缓存**的月结实现（`split_day_segments` 三元组拆段、正则校验等）与 555 行自写回归测试（13 个函数/17 项），应用后 `python -m pytest` 23 passed。两者行为一致但实现明显不同，同时达到 53/53，证明判分基于行为而非同一份实现。盲解副本中未发现参考解/verifier 痕迹（唯一 "verifier" 字样来自初始 `workspace/tests/test_basic.py` 原有注释）；`alt_ws/_verify_oracle.py`、`_verify_e2e.py` 是盲解者按文档自写的独立校验脚本。整改后交付 alt 已与盲解最终代码一致（首轮发现的"轻微清理版"已消除），`evidence/alt_pass.*` 已按新跑更新。
- **公平性（整改后）**：首轮提示的 E2E 既有约定已补入 `BUSINESS_RULES.md` §9（`booking-table`、标题含「预约与结算台」、`prev-page`/`next-page` disabled、新建成功含「预约成功」、取消成功含「已取消」），与初始前端/verifier 断言一致；未再发现文档未写明的隐性要求。

## 4. 反规避结论

- **设计成立项**：`seed_e2e.json` 与演示数据确实不同（18 条、ID 301+、新客户/日期）；`property_seed`（50 条）与 `perf_seed`（3000 条）运行时由固定种子生成、不落盘；多个用例动态新建/修改/取消并立即断言；性能用例同时与 oracle 对照，防"返回空/缓存假数据"；不 import 被测代码、不依赖 workspace 测试；写死演示答案无法通过整体判分（实测对抗 B 为 NOT RESOLVED；对抗 A 被 E2E 拦下；初始/空/部分修复分别为 10/53、不可判分、13/53）。
- **`seed_api` 与演示数据的关系（整改后口径）**：`seed_api` 与演示数据的 24 条预约在空间/客户/起止/状态上同构，仅 `created_at`/`cancelled_at` 不同，因此静态 API 用例可被演示答案硬编码满足（对抗 B 中 2026-12/2027-01 月结与静态用例全过）；但 property（2026-12 随机数据）、performance（3000 条 + oracle）、E2E（`seed_e2e` 报表/交互）与动态写入用例都会拦下，整体仍为 NOT RESOLVED（44/46）。作者已按建议修正 `README.md`、`verifier/README.md`、`docs/SOURCES_AND_LICENSE.md`、`TASK.md`、`API.md` 的表述为"同构自有副本、不读取 workspace 文件"，并在 `verifier/README.md` 写明该边界与实测数字（未重生成 `seed_api`，复核确认该口径准确、可接受）。
- **判定口径与快速模式边界**：`verifier/README.md` 已新增「变体判定口径」——`resolved` 为二值，正式模式 53 条任一失败/报错/跳过即未通过，score 仅作部分分；部分修复 13/53、只修后端 47/53、写死演示月结 44/46 均为未通过。只修后端的对抗 A 在 `--no-e2e` 下 46/46 会记为 `resolved=true`，故 `--no-e2e` 仅用于快速自检、不产出正式通过结论；该边界已在 README/verifier README/TASK §4 写明。

## 5. 发现与处置表

| # | 问题/风险 | 级别 | 首轮处置 | 整改后复核状态（2026-12-21） |
| --- | --- | --- | --- | --- |
| 1 | `evidence/tests.txt` 缺失，但根 `README.md`、`SOURCES` 与 `acceptance/test_ac1` 均引用/要求它 | 中 | 已核实；建议补跑 `pytest acceptance -v` 写入 | **已整改**：`evidence/tests.txt` 已补（12 passed in 121.64s，UTF-8，1817B，SHA-256 已封存）；本机复跑 acceptance **12 passed / 0 failed** |
| 2 | `acceptance/test_ac1` 用 `str(relative_to())` 与 POSIX 期望集合比较，Windows 下 ac1 第二用例必失败 | 中 | 已复现；建议 `as_posix()` | **已整改**：ac1 第 103/110 行、ac4 第 95–96 行均改 `as_posix()`；ac1 两用例通过 |
| 3 | `acceptance/test_ac3:68` 对源码做 `"data/seed.json" not in src` 子串检查，`test_property_oracle.py:3` 注释含该字样导致误判 | 中 | 已核实为注释误报；建议改注释或检查方式 | **已整改**：注释改为"演示种子文件"；ac3 两用例通过（复核记录存在后） |
| 4 | `seed_api` 与演示数据同构，"隐藏 fixture 独立/不同"表述不准确；静态用例可被硬编码演示答案满足 | 中 | 已实测（对抗 B）；建议改声明或重生成 | **已整改（口径修正）**：README/verifier README/SOURCES/TASK/API 五处改为准确表述并写明 44/46、47/53 与拦截机理；未重生成 fixture；复核确认口径准确、整体反规避成立 |
| 5 | E2E 依赖 `预约成功`、`booking-table`、分页按钮 disabled、标题等初始约定，未全部写入 §9 | 低 | 建议补列或放宽断言 | **已整改**：`BUSINESS_RULES.md` §9 已补列（含标题、`booking-table`、disabled、新建/取消成功提示）；复审确认与 E2E 断言一致 |
| 6 | 交付 alt 为盲解副本的轻微清理版；`ui/` 与 `ui-alt/` 截图字节相同 | 低 | 已核实无隐藏回归；建议如实注明 | **已整改**：alt 改为盲解最终代码（含 555 行自写测试）并重生成补丁、重跑 `alt_pass.*`、同步 reference README 差异说明；alt 独立复跑 53/53、100.0、32.29s。截图仍字节相同（SHA-256 相同），属正常渲染一致，保留说明 |
| 7 | 性能阈值、E2E 依赖 Chromium、并发竞态未压测、视觉仅交互级、模块内共享服务顺序、固定未来日期致将来 `open_ui` 默认月报等待变长 | 低 | 记录为已知局限 | **保留**：与 verifier README 第 9 节一致；另已核对 README/TASK §4/verifier README 对 Chromium 前置与缺失处置（E2E 失败、`resolved=false`，`--no-e2e` 仅自检）的说明，已补齐 |
| 8 | 首轮工作时 `acceptance/test_ac5_sources.py` 邮箱正则修正未提交；`evidence/tests.txt` 未入库 | 低 | 建议一并提交 | **已整改**：已提交 `fb2ea69`（含 ac5 修正、tests.txt 与全部整改）；第二轮文档改动与 `docs/EVIDENCE_HASHES.txt`、`scripts/hash_evidence.py` 复核时尚未提交，作者表示随后提交并给出 commit hash |

**未处置：0**（阻断问题 0；首轮 8 项全部完成处置/整改，其中 #1–#6、#8 已整改复核通过，#7 为保留的已知局限；第二轮尚未提交的文档与哈希清单属作者侧封存动作，不构成技术未处置项）。

## 6. 逐维度复核结论与签字

| # | 维度 | 权重 | 用例数 | 复核结论 | 签字 |
| --- | --- | --- | --- | --- | --- |
| 1 | 时区与自然日归属 | 12 | 4 | 通过：运营时区交集筛选、`+08:00`/`Z` 归一、跨零点、UTC 日期陷阱，含动态新建；E2E 双时区佐证 | reviewer-8247 |
| 2 | 排序、筛选与分页 | 10 | 5 | 通过：`(start_at,id)` 稳定排序、并列 id、先筛选后分页、`total/pages` 自洽、越界页 | reviewer-8247 |
| 3 | 时段冲突与修改/取消 | 12 | 8 | 通过：嵌套/包含/相邻/取消/跨空间、PATCH 排除自身与重叠、已取消不可改 | reviewer-8247 |
| 4 | 拆段计费与 half-up 舍入 | 12 | 5 | 通过：全量金额、39/75 分钟 half-up、3+27 与 15+15、跨月拆段、同日长时段 | reviewer-8247 |
| 5 | 月结汇总与缓存一致性 | 14 | 5 | 通过：12 月/1 月精确值、空月、内部自洽、写后即更新（新增/改时间/取消） | reviewer-8247 |
| 6 | CSV 导出 | 8 | 4 | 通过：全量不截断、本地时间、交集/状态/空间筛选、RFC 4180 逗号/引号转义 | reviewer-8247 |
| 7 | 入参校验与错误码 | 5 | 5 | 通过：naive/非整分钟/时长边界/名称校验/未知资源 404/非法查询 422 | reviewer-8247 |
| 8 | 既有功能回归 | 5 | 4 | 通过：健康检查、空间、创建/改名/取消/幂等、状态过滤、静态页与导出表头 | reviewer-8247 |
| 9 | 独立 Oracle 属性对照 | 8 | 5 | 通过：50 条运行时 fixture 的行/列表分页/月结/导出/动态写入逐项对照 | reviewer-8247 |
| 10 | 性能预算（3000 条） | 2 | 1 | 通过：冷/热月结、导出、筛选列表均在预算内且结果与 oracle 一致（本次性能用例总耗时 2.66s） | reviewer-8247 |
| 11 | 页面交互与跨时区展示（E2E） | 12 | 7 | 通过：上海/洛杉矶展示与筛选、排序翻页、月结、跨时区新建刷新、冲突提示、取消刷新；截图留档 | reviewer-8247 |
| — | 合计 | 100 | 53 | 全部通过；`resolved=true`、score 100.0（参考解与独立实现） | reviewer-8247 |

## 7. 53 个用例与证据对应

`evidence/reference_pass.txt` 与 `evidence/alt_pass.txt` 均含 **53 条逐用例 `[PASS]` 列表**（复核计数：PASS 53 / FAIL 0 / ERR 0 / SKIP 0），与各自 `.json` 的 `tests[]`（53 项）及维度得分一致；`evidence/initial_fail.txt` 为 10 PASS / 43 FAIL；`evidence/partial_fail.txt` 为 13 PASS / 40 FAIL；`evidence/empty_fail.txt` 为 `submission_incomplete`。逐维度对应如下：

| 维度 | 用例数 | 证据文件（53 条 PASS 列表所在） | 关键用例名 |
| --- | --- | --- | --- |
| 时区与自然日归属 | 4 | reference_pass.txt / alt_pass.txt（`tests.test_acceptance_timezone`） | `test_date_filter_matches_business_local_day_not_utc`、`test_offset_inputs_are_normalized_to_same_instant`、`test_cross_midnight_booking_belongs_to_both_local_days`、`test_early_morning_local_booking_is_not_attributed_to_previous_utc_day` |
| 排序、筛选与分页 | 5 | 同上（`test_acceptance_pagination`） | `test_list_order_matches_start_time_then_id`、`test_pagination_pages_partition_the_sorted_list`、`test_date_filter_is_applied_before_pagination_and_total`、`test_status_and_space_filters_combine_with_date`、`test_page_size_bounds_and_page_metadata` |
| 时段冲突与修改/取消 | 8 | 同上（`test_acceptance_conflict`） | `test_nested_booking_is_rejected`、`test_containing_booking_is_rejected`、`test_adjacent_bookings_are_allowed`、`test_cancelled_booking_does_not_block_the_slot`、`test_patch_excludes_self_and_checks_new_overlap`、`test_patch_cancelled_booking_is_rejected` 等 8 条 |
| 拆段计费与 half-up 舍入 | 5 | 同上（`test_acceptance_billing`） | `test_all_seed_booking_amounts`、`test_half_up_rounding_not_bankers_or_float`、`test_segment_level_rounding_for_cross_midnight`、`test_cross_month_booking_splits_amount_and_report_attribution`、`test_same_day_long_booking_amount_and_report` |
| 月结汇总与缓存一致性 | 5 | 同上（`test_acceptance_report`） | `test_december_2026_report_exact_totals`、`test_january_2027_report_attributes_cross_year_segments`、`test_empty_and_cancelled_only_months`、`test_report_internal_consistency`、`test_report_reflects_writes_immediately` |
| CSV 导出 | 4 | 同上（`test_acceptance_export`） | `test_full_export_matches_oracle_and_is_not_truncated`、`test_export_date_filter_uses_overlap_semantics`、`test_export_status_and_space_filters`、`test_csv_quoting_roundtrips_special_customer_names` |
| 入参校验与错误码 | 5 | 同上（`test_acceptance_validation`） | `test_naive_and_badly_formatted_datetimes_are_rejected`、`test_duration_bounds_are_enforced`、`test_customer_name_validation_and_trim`、`test_unknown_resources_return_404`、`test_invalid_query_parameters_return_422` |
| 既有功能回归 | 4 | 同上（`test_regression_basic`） | `test_health_and_spaces`、`test_create_get_patch_name_cancel_and_idempotent_cancel`、`test_status_filter_without_date`、`test_static_frontend_and_export_header` |
| 独立 Oracle 属性对照 | 5 | 同上（`test_property_oracle`） | `test_all_booking_rows_match_oracle`、`test_list_filters_and_pagination_match_oracle`、`test_report_matches_oracle_for_months`、`test_export_matches_oracle`、`test_dynamic_writes_match_oracle_and_month_attribution` |
| 性能预算（3000 条） | 1 | 同上（`test_performance`） | `test_report_export_list_within_budget_and_correct` |
| 页面交互与跨时区展示（E2E） | 7 | 同上（`test_ui_e2e`） | `test_ui_display_and_date_filter_independent_of_browser_timezone[Asia/Shanghai\|America/Los_Angeles]`、`test_ui_pagination_order_and_controls`、`test_ui_monthly_report_matches_oracle`、`test_ui_create_cross_midnight_in_foreign_timezone_and_refresh_report`、`test_ui_conflict_message_and_no_booking_created`、`test_ui_cancel_booking_refreshes_list_and_report` |

证据封存与可追溯：`docs/EVIDENCE_HASHES.txt`（`python scripts/hash_evidence.py` 生成）给出 evidence 原始输出、三份补丁、截图与本记录的 SHA-256；复核已核对 **17/17 条一致**（复核时该文件为本轮更新前版本；本轮更新本记录后由作者重新生成并随 Git 提交封存，可用 `git show <commit>:<path>` 复核）。本机复跑输出另存 `clawhunt-mcp/tmp/build-8247/review-8247/`（`ref_full.*`、`initial_full.*`、`empty.*`、`partial_noe2e.*`、`alt_full.*`、`alt_full_after.*`、`acceptance_after.txt` 等）。

## 8. 合规/授权与环境前置核对

- **来源与授权**：`docs/SOURCES_AND_LICENSE.md` 明确原创声明、虚构数据声明、第三方依赖与许可证表、AI 训练/评测/改写授权；§5 已附 MIT 授权条款原文节选，并写明合规扫描脚本路径 `acceptance/test_ac5_sources.py` 与运行命令；`LICENSE` 为 MIT。ac5 实跑 2 passed（敏感信息/虚构名单/禁止数据库与凭据文件扫描），未发现真实数据、凭证或个人隐私。`docs/EVIDENCE_HASHES.txt` 与 `scripts/hash_evidence.py` 提供证据封存与复核入口。
- **环境前置与 Chromium**：根 `README.md` 顶部已写明依赖安装、`python -m playwright install chromium` 命令、Chromium 版本随 playwright 锁定（本机 1.62.0 → chromium-1234）及缺失处置（正式判分不加 `--no-e2e`，缺 Chromium 则 E2E 失败、`resolved=false`；`--no-e2e` 仅快速自检）；`task/TASK.md` §4 已写评测前置；`verifier/README.md` 说明 E2E 生命周期与快速模式边界。复核确认与 `conftest.py` 行为一致（Chromium 启动失败时 `pytest.fail`，不会静默跳过）。
- **变体判定口径**：`verifier/README.md` 已新增「变体判定口径」，明确 `resolved` 二值判定与 score 仅为部分分，13/53、47/53、44/46 均未通过；与 `rubric.py` 实现一致（复核已读源码并对照实跑）。
- **证据与版本**：首轮整改提交 `fb2ea69` 已包含 ac5 邮箱正则修正、tests.txt 与全部整改；复核时第二轮文档补充（README/TASK/verifier README/SOURCES）与 `EVIDENCE_HASHES.txt`、`hash_evidence.py` 尚未提交，作者表示随后统一提交并给出 commit hash；交付前应确保工作树干净。

## 9. 对 5 条客户验收的逐条复核结论

1. **一道完整的题（任务说明/初始 workspace/参考解/verifier 齐全）**：**通过**。`TASK.md` 含背景、4 组现场反馈、要求与提交约束；初始项目可运行且 6 条可见测试全绿；参考解 7 文件贴与 `fixed_files/` 一致；verifier 11 维 53 用例；`evidence/tests.txt` 已补齐，交付物级验收 12/12 通过。
2. **环境能独立启动并稳定复现**：**通过**。`python run.py` 契约、独立 `APP_DB_PATH`/`APP_SEED_FILE`/`PORT`；ac2 通过（冷启动契约、两次全新启动输出一致、6 条可见测试通过）；参考解与替代实现两次独立全量运行均为 53/53；Chromium 前置与缺失处置已写入 README/TASK/verifier README。
3. **verifier 由工程师独立设计并复核，覆盖功能与回归、正确性，含性能与视觉交互**：**通过**。独立 oracle + 属性对照（50 条随机）、3000 条性能+正确性、Playwright 双时区（上海/洛杉矶）7 条 E2E 与截图；black-box 启动；ac3 两用例通过；本 `docs/VERIFIER_REVIEW.md` 即独立复核记录（含 11 维度逐维签字与 53 用例证据对应）。
4. **不完整实现与规避测试不能通过；不同正确实现都能通过**：**通过**。初始 10/53、空提交不可判分、部分修复 13/53、只修后端 47/53（E2E 拦截）、演示答案硬编码 44/46（property/perf 拦截，E2E 逻辑亦会失败）；参考解与盲解最终实现均 53/53、100.0。`seed_api` 同构性与拦截机理已如实写入文档，反规避结论成立。
5. **附来源与授权说明**：**通过**。原创/虚构/第三方许可/AI 训练评测授权完整，MIT 条款节选与 ac5 扫描路径已附；ac5 通过；无真实数据、凭证或隐私；证据 SHA-256 清单可核对。

**交付物级验收实跑（整改后）**：`python -m pytest acceptance -v` → **12 passed / 0 failed**（本机 130.09s）；`evidence/tests.txt` 记录作者实跑 12 passed in 121.64s；ac1、ac2、ac3、ac4、ac5 全部通过。首轮 3 处失败已全部消除。

## 10. 整改后复核确认

- **复核时间**：2026-12-21 20:52–20:58（Asia/Shanghai）。
- **复核命令与结果**：
  1. 核对整改提交：`git log --oneline` → `fb2ea69`（首轮整改）、`cd89a7d`（初始交付）；`git status` 显示第二轮文档补充与 `EVIDENCE_HASHES.txt`/`hash_evidence.py` 待提交。
  2. `python -m pytest acceptance -v`（REPO 根目录）→ **12 passed in 130.09s**；与 `evidence/tests.txt`（1817B、UTF-8、12 passed in 121.64s）一致。
  3. `python verifier/run_verifier.py --workspace task/workspace --patch task/reference_solution/variants/alt_solution.patch`（全量）→ **53 passed / 0 failed，resolved=true，score 100.0，E2E 启用，32.29s**；与 `evidence/alt_pass.*`（53 passed、100.0、34.84s / pytest 33.54s）一致。
  4. `alt` 补丁应用后 `python -m pytest` → **23 passed**（6 既有 + 17 盲解自写，3.13s）；`tests/test_regression.py` 555 行/13 函数。
  5. 逐项核对整改点：ac1/ac4 `as_posix()`；`test_property_oracle.py` 注释改"演示种子文件"；五处 `seed_api` 声明改为"同构自有副本/不读取 workspace 文件"并写 44/46、47/53；`BUSINESS_RULES.md` §9 补 `booking-table`/标题/disabled/预约成功/已取消；README 顶部 Chromium 安装/版本/缺失处置；TASK §4 评测前置；`verifier/README.md` 变体判定口径；SOURCES §5 MIT 节选与 ac5 路径——均与源码/实跑一致。
  6. 核对 `docs/EVIDENCE_HASHES.txt`：更新本记录前 17 条 SHA-256 与文件逐一比对 **17/17 一致**；本轮更新本记录后仅 `docs/VERIFIER_REVIEW.md` 条目变为旧值（其余 16/17 仍一致），需作者重新生成。
- **结论**：首轮 8 项发现中 #1–#6、#8 已整改并复核通过，#7 为保留的已知局限；无新增阻断项；**未处置：0**。唯一剩余为作者侧封存动作：提交第二轮文档与 `EVIDENCE_HASHES.txt` 的更新版本并给出 commit hash。

## 11. 遗留风险与局限

- **性能与环境**：3000 条预算为月结首次 <3.0s、重复 <1.5s、导出 <3.0s、筛选列表 <1.5s；本次参考解性能用例总耗时 2.66s（含客户端与 oracle 计算），通过；但阈值与机器/并发相关，未在明显更慢或高并发环境复测。
- **E2E 依赖**：需 Playwright + Chromium；无浏览器环境只能 `--no-e2e`（不构成正式通过，见 §4 快速模式边界与 README 缺失处置）。
- **并发**：SQLite 写事务与冲突检查的并发竞态未被 verifier 压测（verifier README 已声明），同一空间并发下单语义仅有参考解设计说明，无压力证据。
- **视觉**：仅 DOM 文本/可见性/交互断言 + 整页截图，无像素级视觉回归、无多浏览器矩阵；`evidence/ui` 与 `evidence/ui-alt` 截图字节相同（SHA-256 相同，属两实现渲染一致）。
- **时间与顺序**：用例使用 2026-11 ~ 2028-01 固定日期；将来运行 `open_ui` 默认月报可能为空，会多等一次 12s（不失败）。模块内共享服务依赖 pytest 文件顺序，`run_verifier.py` 已禁随机化。

## 12. 签署

复核人：`reviewer-8247（独立复核工程师 · 独立子智能体）`

日期：2026-12-21

复核结论：**通过（整改后复核通过）**——首轮 8 项发现全部处置完毕（#1–#6、#8 已整改并实跑复核通过，#7 为已声明的已知局限），`未处置：0`，无阻断问题。交付物级验收 12/12 通过；参考解与盲解最终实现均 53/53、100.0；要求交付前完成作者侧封存动作：提交第二轮文档与 `docs/EVIDENCE_HASHES.txt` 更新版本（含本记录最新 SHA-256）并给出 commit hash。
