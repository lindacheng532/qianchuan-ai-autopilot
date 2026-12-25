# 开发进度

## Phase 1：基础工程与 Mock 盯盘闭环

- [x] 创建仓库 README
- [x] 初始化 FastAPI 服务入口与健康检查
- [x] 初始化 Vue 3 + Element Plus 管理界面
- [x] 添加 Docker Compose（前端、后端、MySQL、Redis）
- [x] 建立 SQLAlchemy 数据模型和演示数据初始化
- [x] 添加 Alembic 数据库迁移基线
- [x] 为规则增加 last_checked_at 调度检查点迁移
- [x] 增加 Celery Worker 与 Celery Beat 服务
- [x] 每分钟扫描到期规则，按各自 interval_minutes 执行规则检查
- [x] 使用 Redis 规则级锁，避免多个 Worker 并发重复检查同一规则
- [x] 手动执行一轮规则检查 API
- [x] ROI 触发告警与告警列表 API
- [x] 驾驶舱读取账户、计划、规则、告警数据
- [x] 规则管理前端页面（可视化编辑参数；自动执行开关强制关闭）
- [x] 规则支持按账户、广告计划绑定适用范围
- [x] 告警确认/关闭操作（状态流转与操作日志）
- [ ] 审批、操作日志与安全保护测试
- [ ] 自动化测试与持续集成

## 当前可用 API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | /api/v1/health | 健康检查 |
| GET | /api/v1/accounts | 账户列表 |
| GET | /api/v1/plans | 计划列表，可按 account_id、status 筛选 |
| GET | /api/v1/plans/{plan_id} | 计划详情 |
| GET | /api/v1/rules | 规则列表 |
| POST | /api/v1/rules | 新建规则 |
| PUT | /api/v1/rules/{rule_id} | 修改规则 |
| POST | /api/v1/monitor/run-once | 手动运行一次规则检查 |
| GET | /api/v1/alerts | 告警列表，可按 status 筛选 |\n| POST | /api/v1/alerts/{alert_id}/acknowledge | 确认告警 |\n| POST | /api/v1/alerts/{alert_id}/resolve | 关闭告警 |

## 规则适用范围\n\n- 规则可指定一个或多个账户；不选择账户表示全部账户。\n- 规则可进一步指定一个或多个广告计划；不选择计划表示所选账户下全部计划。\n- 账户与计划同时指定时取交集；后端校验计划是否属于所选账户。\n- 规则范围使用内部数据库 ID，避免不同账户存在相同平台计划 ID 时误匹配。\n- 旧规则范围字段为空，默认继续监控全部账户和计划。\n- 多条规则同时命中同一计划时，按 priority 从小到大判断，只由最高优先级的命中规则生成 ROI 告警。\n- 告警冷却时间对已关闭告警同样生效；未关闭告警持续去重。\n\n## 告警处理行为

- 新告警默认状态为 OPEN（待处理）。
- 确认操作将 OPEN 更新为 ACKNOWLEDGED；重复确认不会重复写操作日志。
- 关闭操作允许 OPEN 或 ACKNOWLEDGED 更新为 RESOLVED；重复关闭不会重复写操作日志。
- 不存在的告警返回 404，不允许的状态流转返回 409。
- 每次实际状态变更写入 operation_log，记录告警 ID、标题和前后状态。
- 告警确认/关闭只改变本系统告警状态，不会操作广告计划。

## 定时监控行为

- Celery Beat 每 60 秒触发一次 due-rule 扫描。
- 每条启用规则根据自己的 interval_minutes 判断是否到期。
- Redis 锁按规则 ID 隔离，防止并发重复检查。
- 检查成功后更新 MonitorRule.last_checked_at。
- 当前定时任务仍只创建告警，不会调用广告平台接口或暂停计划。
- 规则级锁是并发保护措施，不等同于广告操作幂等执行系统。\n- 多规则命中同一计划时，按优先级仅保留最高优先级命中告警；冷却期内不重复生成同类告警。

## 当前默认规则

- 轮巡间隔：10 分钟（每条规则可单独配置）
- 统计周期：当天累计（TODAY）
- 最低消耗：100 元
- ROI 条件：严格小于 1.5
- 规则动作：PAUSE 类型告警
- 自动执行：关闭

## 数据库迁移说明

- 新部署：Alembic baseline 会创建缺失表，再应用后续迁移。
- 从旧版本升级：baseline 使用 checkfirst 保留已有表和数据，再增加调度字段。
- 应用启动前由 migrate 一次性容器执行 alembic upgrade head。
- baseline 不提供破坏性 downgrade，避免误删现有业务数据。

## 安全边界

当前规则引擎只创建告警事件，不会调用广告平台，不会暂停、修改或恢复广告计划。账户、计划和报表数据均为本地 Mock 数据。
