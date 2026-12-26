# 经营分析 V2：历史指标快照与趋势分析技术设计

## 1. 目标与边界

- 每 30 分钟保存一次现有计划指标快照。
- 提供账户/计划/时间范围筛选的只读历史查询 API。
- 经营分析页面展示单计划消耗、成交金额、ROI 趋势。
- 当前仅使用 Mock 数据；不接真实千川 API，不操作计划、预算、出价或状态。
- 不修改经营分析 V1 的汇总口径和现有监控规则；`auto_execute=false` 保持不变。

## 2. 数据模型

表：`metric_snapshot`

| 字段 | 含义 |
|---|---|
| id | 主键 |
| account_id | 内部账户 ID |
| ad_plan_id | 内部计划 ID |
| plan_id | 平台计划 ID |
| stat_window | 指标统计窗口，例如 TODAY |
| spend / revenue / roi | 采集时点的原始指标 |
| source_updated_at | 当前计划指标的源更新时间 |
| captured_at | 系统实际采集时间（UTC） |
| capture_bucket | UTC 半小时采集槽位 |
| quality_status | OK / WARNING |
| quality_flags | JSON 质量标记数组 |
| is_mock | 是否为 Mock 数据 |

唯一约束：`(ad_plan_id, capture_bucket)`。一个计划在一个半小时槽位最多一条快照。索引覆盖 account_id、ad_plan_id、plan_id、captured_at。

## 3. 时间与质量规则

- 数据库时间使用 UTC naive datetime，与项目现有 DATETIME 约定一致；API 时间参数支持 ISO 8601 时区偏移。
- `captured_at` 是系统采集时刻；`source_updated_at` 是计划当前指标源更新时间，不得相互替代。
- 源更新时间缺失：`SOURCE_TIME_MISSING`。
- 源更新时间超过采集时刻 5 分钟：`SOURCE_TIME_IN_FUTURE`。
- 源更新时间距采集时刻超过 30 分钟：`STALE`。
- 源更新时间早于上一条快照：`SOURCE_TIME_REGRESSED`。
- 统计窗口与上一条快照不同：`STAT_WINDOW_CHANGED`。
- 统计窗口相同但消耗或成交金额低于上一条快照：`COUNTER_RESET`。
- 同槽位重复采集：跳过，不重复写入；数据库唯一约束是最终并发保护。
- 当前版本不计算相邻快照差值，不计算小时/日新增，不将累计值回落解释为负增长。图表展示原始观测值并在质量异常点显示标记。

## 4. 调度任务

- Mock 指标刷新：Celery Beat 每 10 分钟执行 `app.tasks.mock_metrics.refresh_mock_plan_metrics`。
- Mock 指标刷新只查询 `AdPlan.is_mock=true` 的计划；运行中计划的消耗每次增加 1.00、成交金额每次增加 1.50，并重新计算 ROI；暂停计划只刷新源更新时间，不增加累计指标。
- 以 `data_updated_at` 作为每个计划的刷新检查点，10 分钟内重复投递会跳过，避免任务重试造成指标重复增长。
- 非 Mock 计划完全不修改；刷新任务只访问本地数据库，不调用千川 API。
- 历史快照：Celery Beat 使用 `crontab(minute="*/30")` 调度，任务名为 `app.tasks.snapshots.capture_plan_metric_snapshots`。
- 快照任务采集所有计划的当前存储指标并写入历史快照；唯一约束与采集槽位查询共同保证同槽位重复采集幂等。

## 5. API

`GET /api/v1/analytics/snapshots`

查询参数：
- `account_id`：内部账户 ID，可选。
- `ad_plan_id`：内部计划 ID，可选，优先用于避免跨账户平台计划 ID 重复。
- `plan_id`：平台计划 ID，可选；如平台计划 ID 可能跨账户重复，需同时传 account_id。
- `start_at`、`end_at`：ISO 8601 时间，可选；默认最近 7 天。
- `limit`：1–10000，默认 1000。

响应包含 items、total、时间范围、read_only 和 `metric_semantics=RAW_CUMULATIVE_OBSERVATIONS`。结果按 captured_at、id 升序。接口只读。

## 6. 前端

- 在现有经营分析页面计划明细之后增加“历史趋势”。
- 选择单个计划和近 24 小时/近 7 天/近 30 天。
- 同一图表展示消耗、成交金额和 ROI；金额和 ROI 使用独立 Y 轴。
- 质量异常采集点显示标记，Tooltip 展示质量标记。
- 明确提示数据是统计窗口累计原始观测值，不代表区间新增量。
- 没有快照时显示空状态，等待首轮定时采集。

## 7. 自动化测试与验收

- 半小时槽位重复执行幂等。
- 过期源数据标记。
- 累计值回落标记为 COUNTER_RESET。
- 统计窗口变化、源更新时间倒退标记。
- 账户、计划、时间范围筛选及空结果。
- 现有经营分析测试继续通过。
- GitHub Actions 后端 pytest 与前端 TypeScript/Vite 构建通过。
- 用户本地迁移和 Docker 部署后检查定时任务、快照记录、趋势图和只读安全边界。
