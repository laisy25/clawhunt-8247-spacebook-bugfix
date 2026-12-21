# 来源与授权说明（ClawHunt #8247）

> 交付物：一道完整的「全栈 Coding 复杂任务：缺陷修复」benchmark 题（任务说明 + 初始 workspace + 参考解 + verifier + 来源授权）。
> 仓库：`https://github.com/laisy25/clawhunt-8247-spacebook-bugfix`（公开）。
> 生成日期：2026-12-21。

## 1. 结论摘要

| 项目 | 结论 |
| --- | --- |
| 代码与文档 | 全部由投标方原创编写，**未复制**任何第三方源码、模板或题面；无外部素材。 |
| 数据 | 全部为**虚构示例**（空间名、客户名、预约、金额、日期），由仓库内生成脚本确定性生成；**无真实生产数据、无个人信息、无有效凭证**。 |
| 第三方依赖 | 均为通过包管理器安装的开源库（未打包进仓库）；许可证见第 4 节，全部兼容商业使用与 AI 训练/评测。 |
| 授权范围 | 原创内容按 **MIT License** 授权；明确允许客户用于 **AI 模型训练与评测**、**改写加工**、再分发与商业使用，保留版权与许可声明即可。 |
| 合规 | 客户名/机构名/空间名均为虚构（带「（示例）」或虚构品牌名）；无手机号、邮箱、身份证号、地址、真实订单、真实客户信息；无 API Key / Token / 密码 / 私钥。 |

## 2. 代码、文档与题目来源

- **作者**：laisy25（ClawHunt #8247 投标方），独立设计与实现，2026-12-21。
- **原创范围**：
  - `task/TASK.md`（任务说明与 bug report 场景，依据真实全栈运营后台的常见缺陷模式重新构建）；
  - `task/workspace/`（FastAPI + SQLite + 原生 JS 单页项目：后端 10 个模块、前端 5 个文件、演示数据、6 条基础测试、业务规则与接口契约文档）；
  - `task/reference_solution/`（7 个修复文件与 `solution.patch`、根因说明）；
  - `verifier/`（黑盒判分入口、独立 oracle、11 个维度 53 个用例、静态/运行时 fixture、权重与报告）；
  - `acceptance/`、`scripts/`、`docs/`、`README.md`、`evidence/`。
- **参考解与 verifier 的关系**：verifier 的 oracle 只依据 `docs/BUSINESS_RULES.md` / `docs/API.md` 独立重写（逐日枚举求交集、整数 half-up 等），不 import 被测代码；参考解与独立工程师的盲解实现（见 `task/reference_solution/variants/alt_solution.patch`）均通过同一套黑盒用例，证明判分基于行为而非实现。
- **未使用**：没有使用任何第三方题目、开源项目源码、数据集、图片、字体或文案；不需要额外署名。

## 3. 数据来源与可追溯性

| 数据/配置 | 来源 | 获取方式 / 文件 |
| --- | --- | --- |
| 演示空间（4 个）与费率 | 原创虚构（静音工位 A-01/A-02、会议室·青竹/远山） | `task/workspace/scripts/gen_seed.py` → `data/seed.json` |
| 演示预约（24 条）与客户名 | 原创虚构（"陈一诺（示例）"、"青禾科技, 行政部"、"青禾\"工作室\"" 等，全部为虚构名单） | 同上；`gen_seed.py` 内 `BOOKINGS` 常量 |
| verifier 静态 fixture（API 24 条 / E2E 18 条） | 原创虚构；`seed_e2e` 与演示数据不同；`seed_api` 与演示数据同构但由 verifier 自有副本提供（不读取 workspace 文件；硬编码演示答案会被属性/性能/E2E 拦下） | `verifier/data/gen_fixtures.py` → `seed_api.json`、`seed_e2e.json` |
| 属性测试与性能测试数据（50 / 3000 条） | 运行时由固定随机种子生成（`random.Random(8247)`），不落盘 | `verifier/data/generators.py` |
| 运营时区与费率口径 | 产品口径设定：UTC+08:00（Asia/Shanghai，无夏令时）、按分钟计费、half-up 到分 | `task/workspace/docs/BUSINESS_RULES.md` |
| 环境变量与运行契约 | 原创接口约定 | `task/workspace/docs/API.md`、`README.md` |

**虚构性与合规声明**：

- 所有日期位于 2026-11 至 2027-02（评测用未来日期，纯虚构）；所有客户/机构名（星澜设计工作室、青禾科技、远山咨询、星河传媒、云栖空间等）均为虚构，如与现实名称雷同纯属巧合。
- 演示数据不含电话、邮箱、证件号、地址、真实人名、真实订单号、真实金额流水、有效凭证或密钥。
- 自动检查：`acceptance/test_ac5_sources.py` 会对交付物全仓扫描 token/密钥/私钥/邮箱/手机号/证件号等模式，并校验种子数据客户名均来自虚构名单；`evidence/tests.txt` 记录了该检查的通过输出。

## 4. 第三方依赖与许可证

以下依赖通过 `pip`（及 `playwright install chromium`）在运行/评测环境安装，**不随仓库分发**，仓库中不包含其源码。许可证信息以各项目官方发布为准。

| 组件 | 本机实测版本 | 许可证 | 用途 | 分发方式 |
| --- | --- | --- | --- | --- |
| Python | 3.14.0（兼容 3.11+） | PSF-2.0 | 运行时 | 环境提供 |
| FastAPI | 0.141.1 | MIT | HTTP API 框架 | pip 安装，未打包 |
| Starlette | 1.6.0 | BSD-3-Clause | FastAPI 依赖（静态文件/测试客户端） | 随 FastAPI 安装 |
| Pydantic | 2.13.5 | MIT | 请求体模型 | pip 安装，未打包 |
| Uvicorn | 0.34.0 | BSD-3-Clause | ASGI 服务器（`python run.py`） | pip 安装，未打包 |
| SQLite | Python 标准库 `sqlite3` | Public Domain | 嵌入式数据库 | Python 标准库 |
| pytest | 9.2.0 | MIT | 现有测试与 verifier | pip 安装，未打包 |
| httpx | 0.28.1 | BSD-3-Clause | verifier HTTP 客户端 | pip 安装，未打包 |
| Playwright（Python） | 1.62.0 | Apache-2.0 | E2E 浏览器自动化 | pip 安装，未打包 |
| Chromium（Playwright 构建） | 随 Playwright 1.62.0 | BSD-3-Clause 等（Chromium 项目） | 无头浏览器（仅评测时下载） | 不随仓库分发 |
| tzdata / zoneinfo 等标准库 | Python 标准库 | PSF-2.0 | 时间处理（本实现使用固定 UTC+8 偏移，无需 tzdata） | 标准库 |
| anyio / h11 / click / typing-extensions 等传递依赖 | 随上述包安装 | MIT / BSD-3-Clause / PSF-2.0 | 传递依赖 | pip 安装，未打包 |

> 本实现未使用任何 GPL/AGPL/商业限制类依赖，也未使用外部 CDN、字体、图标或图片。

## 5. 授权范围（覆盖 AI 模型训练与评测）

1. 本交付物中的原创代码、文档、任务说明、参考解、verifier、验收脚本与虚构数据，按 **MIT License**（见根目录 `LICENSE`）授权。
2. 客户及其授权的评测方可以将上述内容用于：**AI 模型训练、微调、评测与基准测试**；**改写、加工、裁剪、翻译与二次开发**；内部与商业产品的集成与再分发。
3. 使用时保留版权与许可声明（`LICENSE` 与本文档）即可；无需另行付费或逐项申请。
4. 第三方依赖各自遵循其许可证（见第 4 节）；客户运行/评测时按对应许可证使用即可，本交付物不对其作额外限制。
5. 交付物中不包含客户或第三方的保密信息、真实数据或无权对外交付的内容，因此不附带任何第三方授权限制。

**授权条款原文（节选，完整文本见根目录 `LICENSE`）**：

> MIT License — Copyright (c) 2026 laisy25 (ClawHunt #8247 author)
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> 授权范围说明（与 MIT 条款并用，不限制 MIT 授予的权利）：本交付物（任务说明、初始 workspace、参考解、verifier、验收脚本、文档与虚构示例数据）由投标方原创，授权客户及其指定的评测方用于 AI 模型训练、评测、研究与产品开发，允许改写、加工、再分发与商业使用；使用时保留版权与许可声明即可。

**合规扫描实现**：`acceptance/test_ac5_sources.py`（密钥/Token/私钥/邮箱/手机号/证件号模式扫描 + 客户名虚构名单校验 + 禁止数据库/凭据文件）；运行命令 `python -m pytest acceptance/test_ac5_sources.py -q`；实跑结果见 `evidence/tests.txt`（12 passed 中含该 2 项）。

## 6. 合规自查清单

- [x] 无真实生产数据、无真实客户/员工信息、无真实订单与金额流水；
- [x] 无有效凭证（API Key、Token、密码、私钥、证书、Cookie、连接串）；
- [x] 无个人隐私（手机号、邮箱、身份证号、住址、人脸/声音等）；
- [x] 无未授权第三方素材（图片、字体、音频、视频、代码、数据集、题面）；
- [x] 开源依赖清单与许可证已列明；不打包第三方源码；
- [x] 来源可追溯：数据与代码均由仓库内脚本/文件生成，可按第 2、3 节路径核对；
- [x] 授权范围覆盖 AI 模型训练与评测，并允许改写加工；
- [x] 自动扫描：`python -m pytest acceptance/test_ac5_sources.py -q`。

## 7. 变更记录

| 日期 | 版本 | 说明 |
| --- | --- | --- |
| 2026-12-21 | v1.0 | 首次交付：题目、初始 workspace、参考解、verifier、三次实跑证据、独立复核与来源授权说明 |
