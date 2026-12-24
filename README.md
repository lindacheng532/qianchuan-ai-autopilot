# 千川 AI AutoPilot

面向个人自用的抖音电商广告投放监控与辅助决策系统。首期聚焦多账户、广告计划级盯盘、可配置规则、异常通知、AI 诊断和人工审批；真实投放操作必须在获得官方 API 授权后接入。

## 当前开发原则

- **先完成可运行的业务闭环，再接入真实平台 API。**
- 首期使用 Mock 千川客户端模拟账户、计划、报表和暂停操作。
- 默认关闭自动执行：`auto_execute=false`。
- 规则判断由确定性规则引擎完成；LangGraph 只负责诊断、分析和建议，不直接持有广告操作权限。
- 数据缺失、过期、归因不完整或计划状态未知时，只告警，不自动暂停。
- 所有暂停动作都必须经过状态复核、权限校验、幂等控制，并在操作后再次确认状态。

## 首期功能范围

1. 多广告账户统一管理（单管理员，支持 6–20 个账户）。
2. 广告计划列表、计划状态和投放数据概览。
3. 规则管理中心：多规则、账户/计划适用范围、优先级、启停、复制、软删除和版本记录。
4. 定时轮巡与规则检查。
5. 异常事件与网页通知。
6. AI 异常诊断和优化建议。
7. 人工审批与操作审计。
8. 全局/账户级紧急停止和计划排除列表。

## 默认盯盘规则

以下均为可在界面中调整的默认值，不允许在业务代码中写死：

| 参数 | 默认值 |
|---|---:|
| 轮巡间隔 | 10 分钟 |
| 统计周期 | 当天累计 |
| 最低消耗 | 100 元 |
| ROI 止损线 | 1.5 |
| ROI 判断条件 | 严格小于 |
| 触发动作 | 暂停广告计划 |
| 自动执行 | 关闭 |

判断逻辑：在同一统计周期内，计划累计消耗达到最低消耗，且 ROI 满足规则配置的比较条件时，生成触发事件。实际统计范围需与官方报表 API 支持的统计维度保持一致。

## 技术栈

| 层次 | 技术 |
|---|---|
| 前端 | Vue 3、Element Plus、ECharts |
| 后端 API | Python、FastAPI |
| 工作流/诊断 | LangGraph |
| 数据处理 | Pandas、NumPy |
| 数据库 | MySQL 8 |
| 缓存与分布式锁 | Redis |
| 异步任务 | Celery、Celery Beat |
| ORM / 迁移 | SQLAlchemy、Alembic |
| 测试 | Pytest |
| 部署 | Docker Compose、Nginx |

## 关键安全约束

- 不模拟平台登录，不绕过验证码，不使用来源不明的第三方投放接口。
- 真实数据读取和投放操作以巨量引擎官方文档及实际获批权限为准。
- 已暂停计划不重复调用；人工暂停的计划不得被系统擅自恢复或重复干预。
- 执行前重新读取计划状态并验证账户授权、规则版本和数据时效。
- 使用计划级 Redis 锁和幂等键防止并发重复操作。
- API 超时后先查询平台状态，不盲目认定成功或无限重试。
- 暂停后重新查询计划状态，确认操作结果。
- 每次规则执行保存规则参数快照和完整操作日志。

## 本地开发

需要安装 Docker Engine 和 Docker Compose。克隆仓库后，在项目根目录执行：

```bash
git clone https://github.com/lindacheng532/qianchuan-ai-autopilot.git
cd qianchuan-ai-autopilot
docker compose up -d --build
```

访问地址：

- 管理后台：`http://localhost:8080`
- API 文档：`http://localhost:8000/docs`
- 健康检查：`http://localhost:8000/api/v1/health`

首次启动会创建数据库表并写入演示账户、广告计划和默认规则。当前阶段使用 SQLAlchemy 自动建表，后续会补充 Alembic 正式迁移。

## 当前 API

- `GET /api/v1/accounts`：账户列表
- `GET /api/v1/plans`：广告计划列表
- `GET /api/v1/rules`：规则列表
- `POST /api/v1/rules`：新建规则
- `PUT /api/v1/rules/{rule_id}`：修改规则
- `POST /api/v1/monitor/run-once`：手动执行一次规则检查
- `GET /api/v1/alerts`：告警列表

规则检查当前只创建告警，不会暂停任何广告计划。

预计本地依赖：

- Docker Engine / Docker Desktop
- Docker Compose
- Git

开发环境服务：

- FastAPI 后端
- Vue 前端
- MySQL
- Redis
- Celery Worker
- Celery Beat

## 开发阶段

### Phase 1：基础工程与 Mock 闭环
- 初始化前后端工程与 Docker Compose。
- 建立数据库模型和 Alembic 迁移。
- 实现 Mock 账户、广告计划和报表数据。
- 实现可配置规则、轮巡任务、告警事件和操作日志。
- 完成审批与安全保护流程。

### Phase 2：AI 诊断与可视化
- 接入 LangGraph 诊断流程。
- 增加驾驶舱、趋势图、异常分析和日报。
- 增加规则版本比较与执行记录查询。

### Phase 3：官方 API 接入
- 核实并申请所需官方 API 权限。
- 按获批能力实现真实数据读取和操作客户端。
- 先只读验证，再进行人工确认操作，最后评估受限自动执行。

## 仓库结构规划

```text
qianchuan-ai-autopilot/
├── backend/              # FastAPI、规则引擎、任务与数据访问
├── frontend/             # Vue 3 管理界面
├── deploy/               # Docker Compose、Nginx 配置
├── docs/                 # 产品、架构、数据库和接口文档
├── scripts/              # 初始化与开发辅助脚本
├── .env.example          # 环境变量模板（不提交真实密钥）
└── README.md
```

## 重要说明

本项目是个人自用的投放辅助工具，不承诺广告效果或平台审核结果。任何真实广告操作都必须遵守平台规则、账户授权范围和适用法律法规。
