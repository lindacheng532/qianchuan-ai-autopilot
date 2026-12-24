# 开发进度

## Phase 1：基础工程与 Mock 盯盘闭环

- [x] 创建仓库 README
- [x] 初始化 FastAPI 服务入口与健康检查
- [x] 初始化 Vue 3 + Element Plus 管理界面
- [x] 添加 Docker Compose（MySQL、Redis、前后端）
- [x] 建立 SQLAlchemy 数据模型和数据库启动初始化
- [x] 启动时写入演示账户、广告计划和默认 ROI 规则
- [x] 账户列表、计划列表查询 API
- [x] 规则列表、新建、修改 API
- [x] 手动执行一轮规则检查
- [x] ROI 触发告警与告警列表 API
- [x] 驾驶舱读取账户、计划、规则、告警数据
- [ ] Alembic 迁移脚本
- [x] 规则管理前端页面（可视化编辑参数；自动执行开关强制关闭）
- [ ] 账户/计划范围绑定、规则优先级冲突处理
- [ ] 告警确认/关闭操作
- [ ] Celery Beat 定时轮巡与 Redis 幂等锁
- [ ] 审批、操作日志与安全保护测试
- [ ] 自动化测试与部署验证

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
| GET | /api/v1/alerts | 告警列表 |

## 当前默认规则

- 轮巡间隔：10 分钟（当前尚未接入自动调度）
- 统计周期：当天累计（TODAY）
- 最低消耗：100 元
- ROI 条件：严格小于 1.5
- 规则动作：PAUSE 类型告警
- 自动执行：关闭

## 安全边界

当前规则引擎只创建告警事件，不会调用广告平台，不会暂停、修改或恢复广告计划。数据均为本地 Mock 数据。启动时通过 SQLAlchemy create_all 初始化表结构；后续会切换到 Alembic 版本迁移。
