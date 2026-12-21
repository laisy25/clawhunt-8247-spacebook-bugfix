# ClawHunt #8247 · 云栖空间预约与月结台：全栈缺陷修复 benchmark 题

> **一句话选题**：修复共享办公空间预约与月结台在 **UTC+8 日期归属、跨天拆段计费、时段重叠校验、筛选分页与 CSV 导出** 上的一整套全栈缺陷（FastAPI + SQLite + 原生 JS 运营后台）。
>
> **本单交付的不是业务系统，而是一道完整的 benchmark 题**：任务说明 + 初始 workspace + 参考解 + verifier（验收/判分）+ 来源与授权说明，并附三次实跑原始证据与独立复核。

| 项 | 内容 |
| --- | --- |
| 语言 | Python 3.11+（FastAPI + SQLite）+ JavaScript（原生 ES Module，无构建） |
| 软件形态 | Web 全栈应用：REST API + SQLite + 单页运营后台（同一服务在 `/` 提供） |
| 应用领域 | 共享办公空间工位 / 会议室预约与月度结算（SaaS 运营后台） |
| 任务类型 | 缺陷修复（既有项目，跨前端 / 接口 / SQL / 计费 / 缓存 / 导出 / 校验多层） |
| 题面难度设计 | 强模型通过率不高、轻量模型通过率很低：8 类根因、7 个文件、53 个隐藏用例、全部必过才算通过 |
| 仓库 | `https://github.com/laisy25/clawhunt-8247-spacebook-bugfix`（公开） |
| 交付日期 | 2026-12-21 |

## 1. 交付物（客户验收 5 条逐条对应）

| 客户验收 | 交付物 | 位置 / 证据 |
| --- | --- | --- |
| 1 一道完整的题：任务说明、初始 workspace、参考解、verifier 齐全 | 题面 `TASK.md`（背景 + 现场 bug report + 验收/提交约束）、可运行初始项目、7 文件参考补丁、53 用例 verifier | `task/TASK.md`、`task/workspace/`、`task/reference_solution/`、`verifier/` |
| 2 环境能独立启动并稳定复现 | 初始 workspace 与参考解均可 `python run.py` 独立启动；固定依赖、独立 DB/seed、两次全新启动输出一致；`acceptance/test_ac2_reproducible.py` 自动化验证 | `acceptance/test_ac2_reproducible.py`、`evidence/tests.txt` |
| 3 verifier 由工程师独立设计并复核，覆盖功能与回归、正确性检查，含性能与视觉交互检查 | 黑盒 verifier + 独立 oracle + 功能/回归/属性/性能/Playwright E2E；独立复核工程师（未参与实现）实跑并留档 | `verifier/`、`verifier/README.md`、`docs/VERIFIER_REVIEW.md` |
| 4 不完整实现与规避测试不能通过；不同正确实现都能通过 | 部分修复 → 失败；空提交/初始状态 → 失败；只修后端 → 47/53 被 E2E 拦下；写死演示月结 → 44/46 被 property/perf 拦下；独立盲解实现（写法明显不同）→ 53/53 通过 | `evidence/partial_fail.txt`、`initial_fail.txt`、`empty_fail.txt`、`alt_pass.txt`、`task/reference_solution/variants/` |
| 5 附来源与授权说明 | 原创声明、虚构数据声明、第三方依赖与许可证表、AI 训练/评测/改写授权、自动合规扫描 | `docs/SOURCES_AND_LICENSE.md`、`LICENSE`、`acceptance/test_ac5_sources.py` |

## 2. 快速开始

```bash
# 0) 依赖（任务本身只需前四项；E2E 需 playwright + chromium）
python -m pip install -r task/workspace/requirements.txt
python -m pip install -r verifier/requirements.txt
python -m playwright install chromium      # E2E 前置：Chromium 版本随 playwright 包锁定（本机 1.62.0 → chromium-1234）
# 若无浏览器或未装 Chromium：正式判分不要加 --no-e2e（E2E 会失败并 resolved=false）；--no-e2e 仅用于快速自检，不产出正式通过结论。

# 1) 跑初始项目（可选：看 bug 现状）
cd task/workspace && python -m pytest         # 6 passed（现有基础用例只覆盖主路径）
python run.py                                  # http://127.0.0.1:8000

# 2) 对参考解判分（全量 53 用例，含 E2E）
cd <仓库根目录>
python verifier/run_verifier.py --workspace task/workspace --patch task/reference_solution/solution.patch
# → 53 passed；resolved=true；score=100.0

# 3) 对初始状态判分（应失败）
python verifier/run_verifier.py --workspace task/workspace
# → resolved=false

# 4) 一次跑完五种变体并生成 evidence/ 原始输出
python scripts/run_evidence.py

# 5) 交付物级验收（5 条客户验收 → 自动化）
python -m pytest acceptance -v
```

**评测方注意**：给解题模型的输入应只包含 `task/TASK.md` 与 `task/workspace/`；`verifier/`、`task/reference_solution/`、`evidence/` 不要提供给被测模型。参考解与 verifier 都在本仓库公开只是为了客户验收与复核；若直接公开评测，建议评测时另存一份 verifier 并改名隐藏 fixture（或至少保留运行时随机生成的 property/perf 部分）。

## 3. 实跑结果（原始输出见 `evidence/`）

| 变体 | 命令 | 结果 | 原始输出 |
| --- | --- | --- | --- |
| 参考解 | `--patch solution.patch` | **53 passed**；resolved=true；score=100.0；E2E 启用 | `evidence/reference_pass.txt` |
| 初始状态（未修复） | 无补丁 | 10 passed / 43 failed；resolved=false；score=17.0 | `evidence/initial_fail.txt` |
| 空提交（空目录） | 空 workspace | 提交不可判分（`submission_incomplete`）；resolved=false；score=0 | `evidence/empty_fail.txt` |
| 部分修复 | `--patch partial_solution.patch` | 13 passed / 40 failed；resolved=false；score=23.0 | `evidence/partial_fail.txt` |
| 替代实现（独立盲解） | `--patch alt_solution.patch` | **53 passed**；resolved=true；score=100.0；E2E 启用 | `evidence/alt_pass.txt` |

- **三次必跑**：参考解全过（`reference_pass.txt`）、初始状态失败（`initial_fail.txt`）、空提交失败（`empty_fail.txt`）。
- **反规避 / 多解**：部分修复被拒（`partial_fail.txt`）；独立工程师在**不参考参考解与 verifier** 的前提下仅凭 `TASK.md` + 文档修复的实现拿到 53/53（`alt_pass.txt`），证明「不完整实现不能通过、不同正确实现都能通过」。独立复核另做两次对抗：只修后端 → 47/53（E2E 拦下）；参考解 + 写死演示月结 → 44/46（property/perf 拦下）——均 NOT RESOLVED。注意 `seed_api` 与演示数据同构，仅用于静态 API 用例；硬编码演示答案靠 property（随机 50 条）、performance（3000 条 + oracle 对照）、E2E（`seed_e2e`）与动态写入用例拦截，整体无法通过。
- **独立复核**：`docs/VERIFIER_REVIEW.md`（复核人身份/日期/独立性声明、实跑矩阵、对抗性规避尝试、逐维度签字、发现与处置，`未处置：0`）；`docs/EVIDENCE_HASHES.txt` 封存 `evidence/`、补丁与复核记录的 SHA-256（`python scripts/hash_evidence.py` 可重建核验）。
- **视觉留档**：`evidence/ui/ui_report_2026-12.png`（参考解 E2E 月结页整页截图）、`evidence/ui-alt/`。
- **交付物级验收**：`evidence/tests.txt`（`python -m pytest acceptance -v` 的原始输出）。

## 4. 题目与难度设计

**场景**：共享办公空间运营后台（工位/会议室预约 + 月结 + CSV 导出）。既有项目可运行、6 条基础用例全绿，但用户反馈集中在「日期/金额/冲突/导出对不上」。

**8 类根因（真实缺陷簇，不是一眼可见的错字）**：

1. 时间解析先丢时区再当 UTC（`+08:00` 整体偏移 8 小时），且接受 naive / 非整分钟时间；
2. 计费按整笔时长 + 浮点/银行家舍入，未按运营时区自然日拆段、未按段 half-up；
3. 列表按 `id` 排序；日期筛选在分页后按 UTC 开始日期过滤；`total` 用未过滤条件计算；
4. 冲突判定只查「已有预约开始时间是否落在新区间」→ 嵌套/包含漏判、首尾相接误判、取消预约仍占位、PATCH 不排除自身、已取消可改；
5. 月结按 UTC 开始月份归属、整笔挂开始日、不拆段；缓存写入后不失效；
6. 导出忽略状态过滤、按 UTC 过滤/输出时间、手拼 CSV 不转义、排序错、条数可能被截断；
7. 校验缺失：时长/名称/未知空间/非法查询参数/已取消修改的 404/409/422 契约；
8. 前端 `toISOString()` 展示 UTC、日期筛选经浏览器本地时区再转 UTC、`datetime-local` 按浏览器时区解释、写后不刷新月结、不展示业务错误信息。

**为什么难**：同一批根因在 7 个文件、4 个层次产生 20+ 个表面症状；只修前端或只修后端都会在另一侧失败；边界（半开区间、15+15 半分钟进位、跨月、跨零点、月首凌晨、并列开始时间、CSV 转义、缓存失效、非 UTC+8 浏览器）无法靠「看着差不多」通过；verifier 全部必过才算 resolved。轻量模型通常只能修掉表面 1–3 处；强模型也容易漏掉拆段舍入、PATCH 自排除、筛选先于分页、E2E 时区独立、缓存失效中的若干项。

**多解兼容**：判分只观察 HTTP/CSV/页面行为，不检查内部函数、SQL 或文件结构；独立盲解采用与参考解不同的实现写法仍 53/53（详见复核记录）。

## 5. 目录结构

```
clawhunt-8247/
├── README.md                        本文件：交付总览、实跑结果、难度设计
├── LICENSE                          MIT + AI 训练/评测/改写授权说明
├── task/
│   ├── TASK.md                      任务说明（题面：背景、现场 bug report、要求、提交与验收）
│   ├── workspace/                   初始 workspace（含缺陷、可独立启动；6 条基础测试全绿）
│   │   ├── app/                     FastAPI 后端（config/db/timeutil/pricing/repository/services/api/schemas/errors/main）
│   │   ├── frontend/                原生 JS 单页（index.html/app.js/api.js/format.js/styles.css）
│   │   ├── docs/                    BUSINESS_RULES.md（产品口径）、API.md（接口契约）
│   │   ├── data/seed.json           虚构演示数据（4 空间、24 预约；由 scripts/gen_seed.py 生成）
│   │   ├── tests/                   6 条基础用例
│   │   ├── scripts/gen_seed.py      演示数据生成器
│   │   ├── run.py / requirements.txt / pytest.ini / README.md
│   ├── reference_solution/          参考解：solution.patch、fixed_files/（7 文件）、README.md（根因表）
│   │   └── variants/                partial_solution.patch（部分修复）、alt_solution.patch（独立盲解）
│   └── empty_submission/            空提交占位目录（evidence 用）
├── verifier/                        判分器
│   ├── run_verifier.py              入口：--workspace / --patch / --json / --no-e2e / --artifact-dir
│   ├── conftest.py                  子进程黑盒启动、独立 DB/seed、Playwright 夹具
│   ├── oracle.py                    独立参考模型（不 import 被测代码）
│   ├── rubric.py                    11 维度权重（合计 100）与 resolved 规则
│   ├── tests/                       53 个隐藏用例（功能/回归/属性/性能/E2E）
│   ├── data/                        gen_fixtures.py、generators.py、seed_api.json、seed_e2e.json
│   ├── requirements.txt / README.md 依赖、运行、覆盖矩阵、反规避、限制
├── acceptance/                      交付物级验收（5 条客户验收 → 12 个自动化测试）
├── scripts/
│   ├── run_evidence.py              五种变体实跑 → evidence/ 原始输出 + JSON
│   ├── make_patch.py                生成 workspace → 修复 的 unified diff
│   └── ...
├── evidence/                        原始证据（reference/initial/empty/partial/alt + tests.txt + ui 截图）
└── docs/
    ├── SOURCES_AND_LICENSE.md       来源、虚构数据声明、第三方许可证、授权范围、合规自查
    └── VERIFIER_REVIEW.md           独立复核记录（复核人/范围/矩阵/发现与处置/签署）
```

## 6. 复跑与再生成

```bash
python task/workspace/scripts/gen_seed.py          # 重新生成演示数据
python verifier/data/gen_fixtures.py               # 重新生成 verifier 静态 fixture
python scripts/make_patch.py --workspace task/workspace \
  --overlay task/reference_solution/fixed_files \
  --out task/reference_solution/solution.patch     # 重新生成参考解补丁
python scripts/run_evidence.py                     # 重跑五种变体 → evidence/
python -m pytest acceptance -v                     # 重跑交付物级验收
```

环境：Python 3.11+（本机 3.14.0）；除 `verifier` 的 E2E 需要 Playwright + Chromium 外，其余仅需 `task/workspace/requirements.txt`。全程不联网（除首次安装依赖/浏览器）。

## 7. 相关作品（投标方过往同类公开交付）

- [`laisy25/clawhunt-2898-opportunity-history`](https://github.com/laisy25/clawhunt-2898-opportunity-history)：商机字段留痕与阶段历程接口（FastAPI + PostgreSQL 16 + Alembic，真库迁移、游标分页，116 用例）。
- [`laisy25/space-status-2454`](https://github.com/laisy25/space-status-2454)：会员空间平台房态计算服务（四态判定、30 天到期、出租率口径、单元与分组汇总）。
- [`laisy25/clawhunt-2825-crm-payment-plan`](https://github.com/laisy25/clawhunt-2825-crm-payment-plan)：CRM 付款计划金额校验、状态推导、核销与开票状态流转。
- [`laisy25/clawhunt-3182-monitoring-stack`](https://github.com/laisy25/clawhunt-3182-monitoring-stack)：会员空间平台监控栈（Prometheus/Grafana/Alertmanager + 验收脚本）。
- 本单相关的「测试与验收工程」经验：多身份/多轮验收、独立 oracle 对照、E2E 交互检查、证据留档（本仓库即为一例）。

## 8. 已知限制与不含

- **不含**真实业务系统交付、UI 视觉美化、登录鉴权/多租户/支付、Docker/CI 配置、真实云部署；本单交付的是一道可复现的 benchmark 题。
- verifier 不做并发竞态压测；视觉检查为交互级 + 截图留档（不做像素级对比/多浏览器矩阵）；性能阈值与机器相关（3000 条规模、约 10 倍余量）。
- E2E 需要 Chromium；无浏览器环境可用 `--no-e2e` 快速自检，但**不视为正式通过**。
- 演示数据全部虚构（见 `docs/SOURCES_AND_LICENSE.md`）；如与现实名称雷同纯属巧合。
