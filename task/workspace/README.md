# 云栖空间 · 预约与结算台（SpaceBook）

共享办公空间的工位 / 会议室预约与月度结算内部运营后台：FastAPI + SQLite 后端，原生 JS（ES Module，无构建步骤）单页前端，由同一服务在 `/` 提供。

- 业务口径：[`docs/BUSINESS_RULES.md`](docs/BUSINESS_RULES.md)
- 接口契约：[`docs/API.md`](docs/API.md)

## 快速开始

```bash
# 1) 安装依赖（本机已装可跳过）
python -m pip install -r requirements.txt

# 2) 启动（默认 http://127.0.0.1:8000）
python run.py

# 3) 跑现有测试（pytest.ini 已带 -q，无需再传 -q）
python -m pytest
```

首次启动时，若数据库为空，会从 `data/seed.json` 导入演示数据（4 个空间、24 条预约，全部为虚构示例）。
数据库文件默认写到 `data/spacebook.db`（已在 `.gitignore` 中忽略）。

### 常用环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_DB_PATH` | `data/spacebook.db` | SQLite 数据库文件路径（启动时自动建表） |
| `APP_SEED_FILE` | `data/seed.json` | 初始数据 JSON；仅当 `spaces` 表为空时导入 |
| `PORT` | `8000` | 监听端口 |
| `APP_HOST` | `127.0.0.1` | 监听地址 |

```bash
# 例：用独立数据库和种子启动
APP_DB_PATH=/tmp/spacebook-demo.db APP_SEED_FILE=data/seed.json PORT=8010 python run.py
```

## 目录结构

```
app/
  config.py        运行配置：运营时区 UTC+8、时长/分页限制、路径
  db.py            SQLite 建表、事务与种子导入
  timeutil.py      时间解析 / 格式化 / 自然日与自然月边界
  pricing.py       时长与金额计算
  repository.py    SQL 查询（列表、冲突、写入）
  services.py      业务服务：创建/修改/取消/列表/月结/导出
  schemas.py       请求体模型
  api.py           /api/* 路由
  errors.py        ApiError
  main.py          FastAPI 应用、静态页面挂载
frontend/
  index.html       运营后台页面（预约列表、新建预约、月度结算）
  app.js           页面交互逻辑
  api.js           接口访问与错误处理
  format.js        时间与金额格式化
  styles.css       样式
data/seed.json     演示数据（由 scripts/gen_seed.py 生成，全部虚构）
docs/              业务规则与接口契约
scripts/gen_seed.py  重新生成 data/seed.json
tests/             现有基础用例（只覆盖主路径）
run.py             启动入口
```

## 现有测试与已知反馈

`python -m pytest` 的 6 条基础用例当前全部通过，但它们只覆盖主路径，**没有覆盖**跨时区日期、跨天/跨月计费、冲突边界、筛选分页与导出的组合场景。

运营与财务近期反馈了若干数据不一致问题（见任务说明 `TASK.md`）。修复时请以 `docs/BUSINESS_RULES.md` 与 `docs/API.md` 为准，并保持现有页面锚点（`data-testid`）与接口契约不变。

## 数据说明

`data/seed.json` 中的空间、客户名称与全部预约均为虚构示例（"（示例）"、虚构工作室名等），不含真实生产数据、个人信息或任何凭证。
