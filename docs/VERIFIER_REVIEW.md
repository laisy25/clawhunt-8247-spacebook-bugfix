# 独立复核记录（ClawHunt #8247）

- **复核人**：`reviewer-8247（独立复核工程师 · 独立子智能体）`
- **复核日期**：2026-12-21
- **复核对象**：`deliveries/clawhunt-8247/`（题面 `task/TASK.md`、初始 workspace、参考解、变体、verifier、acceptance、evidence、文档）
- **独立性声明**：复核人未参与出题、初始项目、参考解、变体与 verifier 的设计和实现；只在复核阶段接触交付物。本次复核的唯一写入是 `docs/VERIFIER_REVIEW.md`；临时副本、对抗性提交、自跑输出均放在 `clawhunt-mcp/tmp/build-8247/review-8247/`，未改动 `verifier/`、`task/`、`evidence/`、`README.md` 与 `docs/SOURCES_AND_LICENSE.md`。

## 1. 复核范围与方法

1. **规范与用例逐条对照**：通读 `task/TASK.md`、`task/workspace/docs/BUSINESS_RULES.md`、`docs/API.md`，再读 `verifier/run_verifier.py`、`conftest.py`、`oracle.py`、`rubric.py`、`helpers.py`、`data/generators.py` 与全部 11 个 `verifier/tests/test_*.py`，核对断言是否只依赖文档写明的契约（路由、字段、状态码、错误码、排序/分页/计费/时区/导出/页面锚点与文本），是否绑定内部实现（函数名、SQL、文件结构），是否存在文档未定义却被要求的行为。
2. **独立实跑（不采信 evidence 结论）**：在交付仓根目录用 `python verifier/run_verifier.py` 重跑参考解、初始状态、空提交、部分修复、替代实现五个变体，并记录本机实际数字；输出写入临时目录（`ref_full.*`、`initial_full.*`、`empty.*`、`partial_noe2e.*`、`alt_full.*`）。
3. **反规避/规避尝试**：在临时副本构造两个对抗提交——（A）只修后端、前端保持初始（参考解后端 4 文件覆盖到初始 workspace）；（B）参考解 + 把 2026-12/2027-01 月结写死为演示数据答案——分别跑 verifier，确认不能通过。
4. **多解性与公平性**：对比参考解（7 文件）与 `alt_solution.patch`（10 文件，含 `app/db.py`、`app/api.py`、自带 `tests/test_regression.py`）的实现差异；检查盲解工作副本（`clawhunt-mcp/tmp/build-8247/independent-solution/workspace`）是否接触过参考解/verifier；并核对交付 alt 与盲解原件的差异。
5. **交付完整性与合规**：检查 5 条客户验收对应物、`evidence/` 原始输出与 JSON 是否齐全真实、`docs/SOURCES_AND_LICENSE.md` 的来源/许可/AI 训练评测授权/虚构数据声明、敏感信息扫描、README/evidence 数字一致性，并运行 `acceptance/` 交付物级验收。

## 2. 实跑矩阵

| 变体 | 命令要点（REPO 根目录，2026-12-21 实跑） | 实际结果 | 与 `evidence/` 是否一致 |
| --- | --- | --- | --- |
| 参考解 | `--workspace task/workspace --patch task/reference_solution/solution.patch`（全量含 E2E） | **53 passed / 0 failed / 0 error / 0 skipped**；`resolved=true`；score **100.0**；E2E 启用；37.12s（pytest 35.64s） | 一致（evidence：53 passed、100.0、36.51s） |
| 初始状态 | `--workspace task/workspace`（全量） | **10 passed / 43 failed**；`resolved=false`；score **17.0**；E2E 启用；83.97s | 一致（evidence：10/53、17.0、84.29s） |
| 空提交 | `--workspace task/empty_submission` | 不可判分：`submission_incomplete`（缺 `run.py`/`app`/`frontend`）；`resolved=false`；score 0.0；exit 1 | 一致（evidence 同结论） |
| 部分修复 | `--workspace task/workspace --patch task/reference_solution/variants/partial_solution.patch --no-e2e` | **13 passed / 33 failed**（46 个启用用例）；`resolved=false`；score 26.14；E2E 未启用 | 与 evidence 一致（evidence 全量：13 passed / 40 failed、score 23.0；非 E2E 通过数同为 13，E2E 7 条全失败） |
| 替代实现 | `--workspace task/workspace --patch task/reference_solution/variants/alt_solution.patch`（全量含 E2E） | **53 passed / 0 failed / 0 error / 0 skipped**；`resolved=true`；score **100.0**；E2E 启用；38.83s | 一致（evidence：53 passed、100.0、37.18s） |
| 对抗 A：只修后端 | 初始 workspace + 参考解后端 4 文件；全量 | **47 passed / 6 failed**；`resolved=false`；score 89.71；46 个非 E2E 全过，7 条 E2E 中 6 条失败（UTC 展示、日期筛选、跨时区新建、冲突提示、取消刷新等） | 新增对抗，无对应 evidence |
| 对抗 B：写死演示月结 | 参考解 + 2026-12/2027-01 月结硬编码；`--no-e2e` | **44 passed / 2 failed**；`resolved=false`；score 95.91；仅 `test_report_matches_oracle_for_months`（2026-12）与 `test_performance` 失败；E2E 未跑（按用例逻辑，E2E 的 2026-12 月结对照与 2027-01 新建刷新也会失败） | 新增对抗，无对应 evidence |

补充：`evidence/*.txt` 均为 UTF-8、内容自洽，`evidence/*.json` 的 `resolved/score/executed/passed/failed` 与 `.txt` 末段摘要一致；`evidence/ui/ui_report_2026-12.png` 有效（1440×1434，>20KB）。本机实跑数字与 `verifier/README.md` 第 7 节、根 `README.md` 第 3 节一致，**无需修改 README 中的 53/100.0、10/53/17.0、13/53/23.0 等数字**。

## 3. 覆盖与公平性结论

- **规范—用例对照**：11 个维度 53 条用例覆盖职能/回归/正确性/性能/视觉交互，与 `TASK.md` 第 4 节权重（12/10/12/12/14/8/5/5/8/2/12）完全对应。逐条检查后，API 断言均能落到 `API.md` 的字段、状态码与错误码（`SLOT_CONFLICT`/`BOOKING_CANCELLED`/`SPACE_NOT_FOUND`/`BOOKING_NOT_FOUND`/`VALIDATION_ERROR`）、`BUSINESS_RULES.md` 的时区/拆段 half-up/半开区间/交集筛选/排序分页/月结口径/CSV 表头与转义，以及第 9 节页面锚点与文本约定；**未发现断言文档未定义的行为、未发现对内部函数/SQL/文件结构的绑定**。参考解与独立实现都符合文档（53/53 实跑佐证）。
- **黑盒性**：verifier 不 import 被测包（`oracle.py` 与所有 `tests/` 均无 `from app`/`import app`），不读 workspace 的 `data/seed.json`，不依赖 workspace 的 `tests/`；`conftest.py` 以 `subprocess.Popen([sys.executable, "run.py"])` 启动提交，每模块独立临时 DB/seed/端口；oracle 用逐日枚举求交集 + 整数 half-up，与参考解（游标推进）写法独立，且被测实现不可能访问 oracle。
- **顺序与状态**：模块级服务共享，模块内首条静态用例依赖初始 seed（如 billing 全量金额、pagination `FULL_ORDER`、report 12/1 月），后续动态写入集中在其它日期/月份；`run_verifier.py` 固定 `-p no:randomly`。未发现顺序脆弱，但单模块乱序运行个别用例存在理论误报风险（低）。
- **多解性**：参考解改 7 文件（`timeutil/pricing/repository/services` + `frontend/{api,app,format}.js`），用缓存 + 游标拆段；`alt` 改 10 文件，另有 `app/db.py`（种子时间宽松归一化）、`app/api.py`、`frontend` 不同格式化策略、**不缓存**的月结实现与 497 行自写回归测试。两者行为一致但实现明显不同，同时达到 53/53，证明判分基于行为而非同一份实现。盲解副本中未发现参考解/verifier 痕迹（唯一 "verifier" 字样来自初始 `workspace/tests/test_basic.py` 原有注释）；`alt_ws/_verify_oracle.py`、`_verify_e2e.py` 是盲解者按文档自写的独立校验脚本。需如实说明：交付的 `alt_solution.patch` 是盲解副本的**轻微清理版**（`app/db.py` 两行、`app/services.py` 两行加固 + README 文案，并移除了盲解自带的 2 条回归测试）；复核已把这 2 条测试装回 alt 副本重跑，**2 passed**，未隐藏功能回归。
- **轻微公平性提示（低，非阻断）**：E2E 使用初始前端既有文案/结构，但未被 `BUSINESS_RULES.md` 第 9 节全部列明：`预约成功` 文案、`data-testid="booking-table"`、`prev-page`/`next-page` 的 disabled 状态、`预约与结算台` 标题。初始 workspace 均具备，参考解与独立实现都保留并通过；从零重写前端的解题者若改文案有误伤可能。建议在 §9 补列或放宽断言。

## 4. 反规避结论

- **设计成立项**：`seed_e2e.json` 与演示数据确实不同（18 条、ID 301+、新客户/日期）；`property_seed`（50 条）与 `perf_seed`（3000 条）运行时由固定种子生成、不落盘；多个用例动态新建/修改/取消并立即断言；性能用例同时与 oracle 对照，防"返回空/缓存假数据"；不 import 被测代码、不依赖 workspace 测试；`data/seed.json` 写死答案无法通过整体判分（实测对抗 B 为 NOT RESOLVED；对抗 A 被 E2E 拦下；初始/空/部分修复分别为 10/53、不可判分、13/53）。
- **发现的弱点（中，需修正声明或加固）**：`verifier/data/seed_api.json` 与演示数据 `task/workspace/data/seed.json` 并非"独立"——24 条预约的 `space_id`、`customer_name`、`start_at`、`end_at`、`status` **完全一致**，仅 `created_at`/`cancelled_at` 不同；两边的 2026-12、2027-01 月结总额与按日/空间明细、`date=2026-12-31` 的 ID 序列也完全相同。因此静态 API 用例（时区、排序分页、金额、月结、导出）可被"写死演示答案"逐条满足（对抗 B 中 2026-12/2027-01 月结与静态用例全过）。整体判分仍能拦住硬编码：property（2026-12 随机数据）、perf（3000 条）、E2E（seed_e2e 报表）与动态写入用例都会失败。建议二选一：(a) 修正 `README.md`/`verifier/README.md`/`SOURCES_AND_LICENSE.md` 中"隐藏 fixture 与演示数据不同/与演示数据独立"的表述；或 (b) 重生成 `seed_api.json`，让空间/客户/时段至少部分落在演示数据之外（推荐）。
- **快速模式边界**：只修后端的对抗 A 在 `--no-e2e` 下 46/46 全过，按 `rubric.py` 会得到 `resolved=true`；正式模式（E2E 启用）为 47/53、`resolved=false`。README 与 rubric 已注明 `--no-e2e` 仅用于快速自检、不用于正式判分；评测方须用完整模式判分。

## 5. 发现与处置表

| # | 问题/风险 | 级别 | 处置/结论 |
| --- | --- | --- | --- |
| 1 | `evidence/tests.txt` 缺失，但根 `README.md`（§1/§3/§5）、`docs/SOURCES_AND_LICENSE.md`（第 3 节）与 `acceptance/test_ac1_complete_task.py` 均引用/要求它；`pytest acceptance` 的 ac1 第一用例因此失败 | 中（交付证据与文档一致性，不阻断 verifier 结论） | 已核实；建议作者补跑 `python -m pytest acceptance -v` 并写入 `evidence/tests.txt`（复核约束仅允许写本文件，未代改）。需作者跟进 |
| 2 | `acceptance/test_ac1_complete_task.py` 第 102–124 行用 `str(Path.relative_to())` 与 POSIX 风格期望集合比较，Windows 下反斜杠导致 ac1 第二用例必失败（与题面/参考解质量无关）；ac4 第 95–96 行同样写法但因两侧键同构未受影响 | 中（交付脚本跨平台缺陷） | 已实跑复现：7 个文件全因 `app\*.py` vs `app/*.py` 被判缺失。建议统一改 `as_posix()` 或直接比较 `Path`；修复后 ac1 第二用例即可通过。需作者修复 |
| 3 | `acceptance/test_ac3_verifier_quality.py` 第 68 行对测试源码做 `"data/seed.json" not in src` 子串检查，而 `verifier/tests/test_property_oracle.py` 第 3 行仅在**注释**里写"与 workspace 的 `data/seed.json` 完全不同"（并未读取该文件），导致 ac3 第一用例误报失败 | 中（交付验收脚本误判） | 已核实：verifier 测试均未读取 workspace 种子（实际数据来自 `data/generators.py` 与 verifier 自有 fixture）。建议把该注释改为"与 workspace 演示数据不同"，或让 ac3 检查真实读取/导入行为而非注释子串；修复后 ac3 第一用例即可通过。需作者修复 |
| 4 | `seed_api.json` 与演示数据重叠（仅时间戳不同），"隐藏 fixture 独立/不同"声明不准确；静态用例可被演示答案硬编码满足（整体仍被 property/perf/E2E 拦下） | 中（反规避声明与静态 fixture 强度） | 已实测（对抗 B）；整体判分仍正确拒绝硬编码。建议修正声明或重生成 seed_api；不阻断本次通过 |
| 5 | E2E 依赖 `预约成功`、`booking-table`、分页按钮 disabled 等初始前端既有约定，未全部写入 `BUSINESS_RULES.md` §9 | 低（公平性提示） | 参考解与独立实现均通过；建议在 §9 补列或放宽断言，非阻断 |
| 6 | 交付 alt 为盲解副本的轻微清理版（2 处小改 + README 文案 + 移除 2 条盲解自测）；截图 `ui/` 与 `ui-alt/` 字节相同 | 低（披露） | 已核实：被移除的 2 条测试在 alt 上重跑 2 passed，无隐藏回归；盲解副本无 verifier/参考解痕迹。建议在 reference README 中如实注明清理与测试精简 |
| 7 | 性能阈值、E2E 依赖 Chromium、并发竞态未压测、视觉仅交互级+截图、模块内共享服务依赖文件顺序、固定未来日期导致将来 `open_ui` 默认月报等待变长（约 12s/次，不失败） | 低（已知局限） | 与 verifier/README 第 9 节一致，已记录为遗留风险；不影响本次结论 |
| 8 | 复核时交付仓工作树有一处**未提交**改动：`acceptance/test_ac5_sources.py` 的邮箱正则修正（避免把补丁中 `+@pytest.fixture` 误判为邮箱；非复核人所改，ac5 实跑 2 passed）；`evidence/tests.txt` 亦未纳入版本库 | 低（交付姿态/一致性） | 建议作者把该修正与整改项一并提交，保证工作树干净、证据与版本一致 |

**未处置：0**（无阻断问题；以上 8 项均已完成定性并给出修复建议/责任动作，其中 #1–#4、#8 建议交付前处理，#5–#7 为记录与改进建议）。

## 6. 对 5 条客户验收的逐条复核结论

1. **一道完整的题（任务说明/初始 workspace/参考解/verifier 齐全）**：**通过**。`TASK.md` 含背景、4 组现场反馈、要求与提交约束；初始项目可运行且 6 条可见测试全绿；参考解 7 文件贴与 `fixed_files/` 一致；verifier 11 维 53 用例。唯一证据缺口是 `evidence/tests.txt`（见 #1，不影响题本身）。
2. **环境能独立启动并稳定复现**：**通过**。`python run.py` 契约、独立 `APP_DB_PATH`/`APP_SEED_FILE`/`PORT`；ac2 实跑 2 passed（冷启动契约、两次全新启动输出一致、6 条可见测试通过）；本次参考解与替代实现两次独立全量运行均为 53/53。
3. **verifier 由工程师独立设计并复核，覆盖功能与回归、正确性，含性能与视觉交互**：**通过**。独立 oracle + 属性对照（50 条随机）、3000 条性能+正确性、Playwright 双时区（上海/洛杉矶）7 条 E2E 与截图；black-box 启动；ac3 所检查的实质属性（权重、oracle 独立、无内部 import、性能/视觉覆盖、黑盒启动）均满足，其第一用例当前仅因 #3 的注释子串误判而失败；本 `docs/VERIFIER_REVIEW.md` 即独立复核记录。
4. **不完整实现与规避测试不能通过；不同正确实现都能通过**：**通过（附加固建议）**。初始 10/53、空提交不可判分、部分修复 13/53、只修后端 47/53（E2E 拦截）、演示答案硬编码 44/46（property/perf 拦截，E2E 逻辑亦会失败）；参考解与独立实现均 53/53。仅静态 `seed_api` 与演示数据重叠，建议按 #4 加固。
5. **附来源与授权说明**：**通过**。`docs/SOURCES_AND_LICENSE.md` 明确原创声明、虚构数据声明、第三方依赖与许可证表、AI 训练/评测/改写授权，`LICENSE` 为 MIT；ac5 全仓敏感信息/虚构名单扫描通过；未发现真实数据、凭证或个人隐私。轻微：其引用的 `evidence/tests.txt` 缺失（同 #1）。

**交付物级验收实跑**：`ac2` + `ac5` 4 passed；`ac4` 4 passed（120.7s，含参考解/初始/空提交/部分修复/替代实现五变体实跑）；`ac3` 1 passed / 1 failed（第二用例在本文件写入后通过；第一用例被 #3 的注释子串误判拦下）；`ac1` 2 failed（#1 缺 `evidence/tests.txt`、#2 Windows 路径分隔符）。即当前 12 条验收中 **9 passed / 3 failed**，三处失败均为交付脚本/证据/注释问题（#1–#3），不涉及 verifier 判分正确性；修复 #1–#3 后应为 12 passed。

## 7. 遗留风险与局限

- **性能与环境**：3000 条预算为月结首次 <3.0s、重复 <1.5s、导出 <3.0s、筛选列表 <1.5s；本次参考解性能用例总耗时 2.66s（含客户端与 oracle 计算），通过；但阈值与机器/并发相关，未在明显更慢或高并发环境复测。
- **E2E 依赖**：需 Playwright + Chromium；无浏览器环境只能 `--no-e2e`（不构成正式通过，见 §4 快速模式边界）。
- **并发**：SQLite 写事务与冲突检查的并发竞态未被 verifier 压测（verifier README 已声明），同一空间并发下单语义仅有参考解设计说明，无压力证据。
- **视觉**：仅 DOM 文本/可见性/交互断言 + 整页截图，无像素级视觉回归、无多浏览器矩阵；`ui/` 与 `ui-alt/` 截图字节相同。
- **时间与顺序**：用例使用 2026-11 ~ 2028-01 固定日期；将来运行 `open_ui` 默认月报可能为空，会多等一次 12s（不失败）。模块内共享服务依赖 pytest 文件顺序，`run_verifier.py` 已禁随机化。

## 8. 签署

复核人：`reviewer-8247（独立复核工程师 · 独立子智能体）`

日期：2026-12-21

复核结论：**通过（有条件）**——题面、初始项目、参考解、verifier、多解兼容与反规避核心结论均经独立实跑成立；`未处置：0`，无阻断问题。建议交付前完成 4 项非阻断整改：补 `evidence/tests.txt`（#1）、修复 acceptance 的 Windows 路径分隔符（#2）、消除 ac3 对注释中 `data/seed.json` 字样的误判（#3）、修正 `seed_api` 独立性声明或重生成该 fixture（#4）。
