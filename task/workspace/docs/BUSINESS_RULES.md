# 业务规则（产品口径）

> 本文件是「云栖空间 · 预约与结算台」的产品口径，页面、接口、月结报表与导出都必须与它一致。
> 任何实现（前端 / 后端 / SQL）如果与本文件冲突，以本文件为准。

## 1. 时区与时间

1. **运营时区固定为 UTC+08:00（Asia/Shanghai，无夏令时）**。所有「自然日」「自然月」、页面展示、日期筛选、月结归属与 CSV 的本地时间列，都按运营时区计算。
2. 接口中的时间一律是**带时区偏移的 ISO-8601 时刻**（如 `2026-12-31T22:00:00+08:00` 或 `2026-12-30T14:00:00Z`），表示绝对时刻；服务端内部统一换算为 UTC 存储与比较。
3. 时间必须落在**整分钟**（秒为 0）。秒不为 0 或缺少时区偏移的请求一律按无效入参拒绝（HTTP 422）。
4. 页面上的时间输入与展示都按运营时区解释，**不依赖浏览器所在时区**：例如浏览器在洛杉矶的同事打开页面，也必须看到 `2026-12-31 00:30`（运营时区），而不是前一天 16:30。

## 2. 空间与计费

1. 空间（`spaces`）有固定小时费率 `hourly_rate_cents`（单位：分），由初始数据给出，不提供在线增删改。
2. 计费按**分钟**折算：`金额 = 分钟数 × 小时费率 ÷ 60`，单位分，**四舍五入到分，遇 0.5 分进位**（half-up，不使用银行家舍入，也不用浮点近似）。
3. **跨自然日（运营时区零点）的预约必须按自然日拆段**：先拆成若干「自然日段」，每段独立按第 2 条计费，再把各段金额相加得到该预约的 `amount_cents`。
   - 例：费率 4850 分/小时，预约 `2026-12-31 23:45` – `2027-01-01 00:15`（运营时区），拆成 12-31 的 15 分钟与 01-01 的 15 分钟；每段 15×4850÷60 = 1212.5 → 1213 分，合计 2426 分（不是按整笔 30 分钟算出的 2425 分）。
4. `duration_minutes` 是整笔预约的分钟数（结束时刻 − 开始时刻），与拆段无关。
5. 预约时长不得少于 30 分钟，不得多于 7 天（10080 分钟）；必须满足 `结束 > 开始`。
6. 已取消的预约仍保留原始预约区间、`duration_minutes` 与 `amount_cents`（按原始区间计算），但**不计入**月结报表。

## 3. 预约冲突

1. 预约区间是**半开区间** `[start, end)`：`10:00–12:00` 与 `12:00–14:00` 首尾相接，**不算冲突**；`10:00–12:00` 与 `11:59–13:00` 重叠，算冲突。
2. 冲突只在**同一空间**的**已确认（confirmed）**预约之间判断；不同空间互不影响；已取消的预约不占用时段。
3. 两个区间重叠的判定：`A.start < B.end 且 B.start < A.end`。新预约完全落在已有预约内部、完全包住已有预约、或与已有预约部分相交，都属于冲突；不能只看「已有预约的开始时间是否落在新预约内」。
4. 冲突时返回 HTTP 409，错误码 `SLOT_CONFLICT`（详见 `docs/API.md`）。
5. 修改预约（`PATCH`）改时间时同样做冲突判断，但必须**排除当前预约自身**；只改客户名称时不涉及时间，不做冲突判断。
6. 预约一旦取消，不可再修改（`PATCH` 返回 409，错误码 `BOOKING_CANCELLED`）；取消操作本身幂等（重复取消仍返回 200，且状态为已取消）。

## 4. 日期筛选（列表与导出共用）

1. `date=YYYY-MM-DD` 表示运营时区的某个自然日，筛选**与该自然日有交集的预约**：预约区间 `[start, end)` 与 `[当日 00:00, 次日 00:00)`（运营时区）相交即命中。
   - `2026-12-30 22:00` – `2026-12-31 02:00` 的预约同时出现在 `date=2026-12-30` 与 `date=2026-12-31` 的筛选结果中。
   - `2026-12-31 00:30` – `02:00`（运营时区）的预约属于 `date=2026-12-31`，不属于 `2026-12-30`（尽管它的 UTC 日期是 12-30）。
2. 未指定 `status` 时，已确认与已取消的预约都返回；指定 `status=confirmed|cancelled` 时只返回对应状态。
3. `space_id` 过滤同理。

## 5. 列表排序与分页

1. 列表按 `(start_at 升序, id 升序)` 排序；`start_at` 相同时按 `id` 升序，保证顺序稳定、翻页不重不漏。
2. 分页参数 `page`（从 1 开始）与 `page_size`（1–100，默认 10）。`total` 是**满足全部筛选条件**的预约总数；`pages = max(1, ceil(total / page_size))`。
3. `items` 是「先筛选、再排序、再切片」的结果；不允许先分页再筛选。筛选后的 `total`、`pages` 与 `items` 必须自洽。
4. 页码超过 `pages` 时返回空 `items`，`total` 与 `pages` 保持不变。

## 6. 月度结算（`/api/reports/monthly`）

1. `month=YYYY-MM` 表示运营时区的自然月。
2. 只统计**已确认**的预约；按运营时区自然日拆段（同第 2 节），**只统计落在该自然月内的段**。跨月预约（如 `2026-12-31 23:45` – `2027-01-01 00:15`）在 12 月与 1 月各计一段。
3. 每个自然日段的金额按第 2 节规则单独计算；月、日、空间的金额都是对应段金额之和。`minutes` 为对应段的分钟数之和。
4. 汇总口径：
   - `booking_count`：在该月至少有一个自然日段的**不同预约数**（不是段数）。
   - `by_day`：按自然日升序，仅包含有有效段的日期；每项含 `date`、`booking_count`（当日有段的不同预约数）、`minutes`、`amount_cents`。
   - `by_space`：按 `space_id` 升序，仅包含有有效段的空间；每项含 `space_id`、`space_name`、`booking_count`（当月该空间有段的不同预约数）、`minutes`、`amount_cents`。
   - `total_minutes = Σ by_day.minutes`，`total_amount_cents = Σ by_day.amount_cents`；`by_day` 与 `by_space` 的合计必须一致。
5. 报表必须**反映最新数据**：新增、修改或取消预约后，再查询同一月份必须得到更新后的结果（不能返回过期缓存）。
6. 没有任何有效段的月份返回全 0 且 `by_day`、`by_space` 为空数组。

## 7. CSV 导出（`/api/export/bookings.csv`）

1. 筛选语义与列表完全一致（`date`、`status`、`space_id`），但**不分页**：导出满足条件的全部预约，按 `(start_at, id)` 升序。
2. 表头固定为：`id,space_id,space_name,customer_name,start_local,end_local,duration_minutes,amount_cents,status`。
3. `start_local` / `end_local` 为运营时区本地时间，格式 `YYYY-MM-DD HH:MM`；`amount_cents` 为该预约按拆段规则计算的总额（分）。
4. 使用标准 CSV 转义（RFC 4180）：客户名称含逗号、双引号等字符时必须正确加引号/转义，保证任何标准 CSV 解析器都能还原原值。编码 UTF-8（允许带 BOM）。
5. 导出内容中的 `id`、顺序、金额、状态必须与列表接口一致。

## 8. 初始数据与运行契约

1. 服务启动时：若数据库 `spaces` 表为空，从 `APP_SEED_FILE`（默认 `data/seed.json`）导入空间与预约。数据文件中的 `spaces`、`bookings` 字段结构保持不变。
2. 环境变量：`APP_DB_PATH`（SQLite 路径）、`APP_SEED_FILE`（初始数据）、`PORT` / `APP_HOST`（监听地址）。评测会用不同的 `APP_DB_PATH` 与 `APP_SEED_FILE` 启动服务，不得把数据写死或依赖 `data/seed.json` 的具体内容。
3. 启动入口保持 `python run.py`；`/api/health` 返回 `{"status": "ok"}`；前端由同一服务在 `/` 提供。

## 9. 页面约定（供自动化验收）

1. 页面元素锚点（`data-testid`）保持现有结构：`date-filter`、`status-filter`、`search-btn`、`reset-btn`、`booking-table`、`booking-row`（行上带 `data-booking-id`）、`cell-start`、`cell-end`、`cell-duration`、`cell-amount`、`cell-status`、`cancel-btn`、`pagination-info`、`prev-page`、`next-page`、`create-space`、`create-customer`、`create-start`、`create-end`、`create-submit`、`create-message`、`action-message`、`report-month`、`report-load`、`report-total-amount`、`report-total-minutes`、`report-total-count`、`report-day-row`、`report-space-row`。
2. 展示文本约定：
   - 页面标题含「预约与结算台」；
   - 时间列：`YYYY-MM-DD HH:MM`（运营时区）；
   - 金额：`¥` + 元，两位小数（可带千分位逗号）；
   - 状态：`已确认` / `已取消`；
   - 分页信息：`第 {page} / {pages} 页 · 共 {total} 条`；`prev-page` 在第 1 页时 `disabled`，`next-page` 在末页时 `disabled`；
   - `report-total-amount` 为 `¥` + 两位小数；`report-total-minutes` 为整数分钟；`report-total-count` 为整数；
   - 新建成功提示在 `create-message` 展示且包含「预约成功」；取消成功提示在 `action-message` 展示且包含「已取消」。
3. 日期筛选、翻页、新建预约、取消预约、查看月结都必须走真实接口并刷新页面数据：
   - 新建成功后刷新列表与月结；取消成功后刷新列表与月结；
   - 冲突（409）时，在 `create-message` 中展示**包含「冲突」二字**的错误文案（应展示服务端返回的业务提示），且不得新增预约；
   - 列表与月结的展示值必须与接口返回一致。
