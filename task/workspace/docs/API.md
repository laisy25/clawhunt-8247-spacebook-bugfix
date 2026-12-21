# 接口契约（API Reference）

Base URL：`http://127.0.0.1:8000`（`python run.py` 默认端口 8000，可用 `PORT` 覆盖）。
所有接口返回 JSON（CSV 导出除外），UTF-8。时间均为带时区偏移的 ISO-8601 时刻，服务端内部按 UTC 处理，业务自然日/月按运营时区 UTC+08:00 计算（见 `docs/BUSINESS_RULES.md`）。

## 错误结构

业务错误统一为：

```json
{"detail": {"code": "SLOT_CONFLICT", "message": "该时段与预约 #101 冲突，请更换时间或空间"}}
```

| HTTP | code | 场景 |
| --- | --- | --- |
| 404 | `BOOKING_NOT_FOUND` | 预约不存在 |
| 404 | `SPACE_NOT_FOUND` | 空间不存在（创建预约时） |
| 409 | `SLOT_CONFLICT` | 同空间已确认预约时段重叠 |
| 409 | `BOOKING_CANCELLED` | 对已取消预约执行修改 |
| 422 | `VALIDATION_ERROR` | 时间、时长、名称、查询参数等不合法 |

> 请求体字段缺失/类型错误由 FastAPI 默认校验返回 422；其余业务校验返回上表结构。

## 通用常量

- 运营时区：`Asia/Shanghai`（UTC+08:00，无夏令时）。
- 时长：`30 ≤ duration_minutes ≤ 10080`（7 天）；整分钟，秒必须为 0。
- `customer_name`：去除首尾空白后长度 1–40，不允许换行。
- 分页：`page ≥ 1`（默认 1）；`1 ≤ page_size ≤ 100`（默认 10）。
- 列表排序：`(start_at ASC, id ASC)`。
- 列表/导出的 `date` 语义：与运营时区自然日 `[date 00:00, date+1 00:00)` **有交集**的预约。

## GET /api/health

返回 `{"status": "ok"}`。

## GET /api/spaces

返回 `{"items": [{"id": 1, "name": "静音工位 A-01", "hourly_rate_cents": 4850}, ...]}`，按 `id` 升序。

## GET /api/bookings

查询参数（均可选）：`date=YYYY-MM-DD`、`status=confirmed|cancelled`、`space_id=<int>`、`page`、`page_size`。

响应：

```json
{
  "items": [
    {
      "id": 102,
      "space_id": 1,
      "space_name": "静音工位 A-01",
      "customer_name": "星澜设计工作室",
      "start_at": "2026-12-30T14:00:00Z",
      "end_at": "2026-12-30T18:00:00Z",
      "status": "confirmed",
      "duration_minutes": 240,
      "amount_cents": 19400,
      "created_at": "2026-12-20T03:07:00Z",
      "cancelled_at": null
    }
  ],
  "page": 1,
  "page_size": 10,
  "total": 24,
  "pages": 3
}
```

- `total` 为满足全部筛选条件的总数；`pages = max(1, ceil(total / page_size))`。
- `start_at` / `end_at` 返回 UTC（`Z`）文本；客户端按运营时区展示。
- `amount_cents` 按拆段规则计算（见业务规则第 2 节），已取消预约也返回其原始区间的金额与时长。

## POST /api/bookings

请求体：

```json
{"space_id": 3, "customer_name": "星澜设计工作室", "start_at": "2026-12-31T22:00:00+08:00", "end_at": "2027-01-01T01:00:00+08:00"}
```

- `start_at` / `end_at` 必须带时区偏移；可传 `+08:00` 或 `Z`，服务端换算为同一绝对时刻。
- 成功：`201`，返回预约对象（同列表项）。
- 冲突：`409` + `SLOT_CONFLICT`；空间不存在：`404` + `SPACE_NOT_FOUND`；非法入参：`422`。

## GET /api/bookings/{id}

成功 `200` 返回预约对象；不存在 `404` + `BOOKING_NOT_FOUND`。

## PATCH /api/bookings/{id}

请求体（至少一个字段；未传字段保持原值）：

```json
{"start_at": "...", "end_at": "...", "customer_name": "..."}
```

- 成功 `200`，返回更新后的预约对象。
- 已取消预约不可修改：`409` + `BOOKING_CANCELLED`。
- 修改时间时做冲突检查并**排除自身**；只改名称不做冲突检查。
- 时间/时长/名称不合法：`422`；不存在：`404`。

## POST /api/bookings/{id}/cancel

- 幂等：首次取消设置 `status=cancelled`、`cancelled_at`；重复调用仍返回 `200`，状态保持 `cancelled`。
- 不存在：`404` + `BOOKING_NOT_FOUND`。

## GET /api/reports/monthly?month=YYYY-MM

按运营时区自然月统计已确认预约（按自然日拆段，只计落在该月的段）。响应：

```json
{
  "month": "2026-12",
  "timezone": "Asia/Shanghai",
  "booking_count": 18,
  "total_minutes": 1515,
  "total_amount_cents": 202039,
  "by_day": [
    {"date": "2026-12-29", "booking_count": 7, "minutes": 510, "amount_cents": 77025}
  ],
  "by_space": [
    {"space_id": 1, "space_name": "静音工位 A-01", "booking_count": 6, "minutes": 555, "amount_cents": 44863}
  ]
}
```

- `by_day` 按日期升序、仅含有段的日期；`by_space` 按 `space_id` 升序、仅含有段的空间。
- 合口径见 `docs/BUSINESS_RULES.md` 第 6 节；新增/修改/取消后同一月份的查询必须反映最新数据。
- `month` 缺省或格式非法：`422`。

## GET /api/export/bookings.csv

查询参数同列表的 `date` / `status` / `space_id`（不分页，导出全部匹配行）。响应 `text/csv; charset=utf-8`，表头：

```
id,space_id,space_name,customer_name,start_local,end_local,duration_minutes,amount_cents,status
```

- `start_local` / `end_local` 为运营时区 `YYYY-MM-DD HH:MM`；按 `(start_at, id)` 升序；标准 CSV 转义；UTF-8（可带 BOM）。
- 筛选语义与列表一致（含跨自然日交集规则与状态过滤）。

## 运行与数据契约

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_DB_PATH` | `data/spacebook.db` | SQLite 数据库文件；启动时自动建表 |
| `APP_SEED_FILE` | `data/seed.json` | 初始数据 JSON；仅当 `spaces` 表为空时导入 |
| `PORT` | `8000` | 监听端口 |
| `APP_HOST` | `127.0.0.1` | 监听地址 |

`data/seed.json` 结构：

```json
{
  "spaces": [{"id": 1, "name": "...", "hourly_rate_cents": 4850}],
  "bookings": [{"id": 101, "space_id": 1, "customer_name": "...", "start_at": "...Z", "end_at": "...Z", "status": "confirmed", "created_at": "...Z", "cancelled_at": null}]
}
```

> 自动化验收会用 verifier 自带的 `APP_DB_PATH` 与 `APP_SEED_FILE`（可能包含运行时生成的、与演示数据不同的空间/预约/客户名/时间组合）启动服务；实现不得依赖 `data/seed.json` 的具体内容。
