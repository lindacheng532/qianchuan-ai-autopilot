# 千川 AI AutoPilot

面向个人自用的抖音电商广告投放监控与辅助决策系统。当前版本使用 Mock 演示数据，**不会真实读取或暂停千川广告计划**。

## 一、运行环境

推荐使用 Docker Compose v2。宿主机只需安装：
- Git
- Docker Engine（Linux）或 Docker Desktop（Windows/macOS）
- Docker Compose v2

建议至少 2 核 CPU、4 GB 内存和 5 GB 可用磁盘。宿主机无需单独安装 Python、Node.js、MySQL 或 Redis。

## 二、下载与配置

```bash
git clone https://github.com/lindacheng532/qianchuan-ai-autopilot.git
cd qianchuan-ai-autopilot
cp .env.example .env
```

Windows PowerShell：
```powershell
Copy-Item .env.example .env
```

编辑根目录 `.env`，修改数据库密码：
```dotenv
MYSQL_ROOT_PASSWORD=替换为自己的强密码
MYSQL_PASSWORD=替换为自己的应用数据库强密码
```

不要把真实密码提交到 GitHub。当前默认密码仅供本地演示，不能用于公网生产环境。

## 三、一键启动

在项目根目录执行：

```bash
docker compose up -d --build
```

Compose 会构建前后端镜像，并启动：
- MySQL：业务数据库
- Redis：Celery 消息代理和规则分布式锁
- migrate：执行 Alembic 数据库迁移，成功后退出
- backend：FastAPI API 服务
- worker：执行后台规则检查任务
- beat：每分钟调度一次到期规则扫描
- frontend：Vue 管理后台

首次构建需要下载镜像和依赖，耗时取决于网络情况。

## 四、访问系统

| 服务 | 地址 |
|---|---|
| 管理后台 | http://localhost:8081 |
| API 文档 | http://localhost:8000/docs |
| 健康检查 | http://localhost:8000/api/v1/health |

虚拟机或云服务器部署时，将 localhost 替换为服务器 IP，例如 `http://服务器IP:8081`。确保防火墙允许访问 8081；不要向公网开放 MySQL 3307 和 Redis 6379。

## 五、检查服务

```bash
docker compose ps
docker compose logs -f backend
docker compose logs -f worker
docker compose logs -f beat
docker compose logs migrate
```

正常情况下，frontend、backend、worker、beat、mysql、redis 处于运行状态；migrate 显示退出码 0（Exited 0）属于正常，因为它是一次性迁移任务。

检查健康接口：
```bash
curl http://localhost:8000/api/v1/health
```

## 六、定时盯盘如何工作

1. Beat 每 60 秒唤醒一次规则扫描任务。
2. 系统读取所有启用规则。
3. 根据每条规则自己的 `interval_minutes` 和上次检查时间，筛选到期规则。
4. Worker 获取 Redis 规则级锁后执行规则引擎。
5. 检查 ROI、消耗和数据时效，符合条件则创建告警。
6. 检查成功后更新规则的上次检查时间。

例如，规则间隔设置为 10 分钟，系统不会每分钟都对该规则重复计算；Beat 每分钟只是检查它是否已经到期。

## 七、常用命令

```bash
# 启动或更新
docker compose up -d --build

# 查看容器
docker compose ps

# 查看所有日志
docker compose logs -f

# 重启全部服务
docker compose restart

# 停止并删除容器（保留数据库数据卷）
docker compose down

# 仅重建某个服务
docker compose up -d --build backend
docker compose up -d --build worker beat
```

谨慎使用 `docker compose down -v`：它会删除数据库和 Redis 持久化数据。

## 八、当前功能边界

- 账户、计划和投放报表仍为 Mock 演示数据。
- 定时规则检查已接入 Celery Beat / Worker，检查结果只生成告警。
- 当前不会调用千川接口，不会真实暂停、恢复或修改广告计划。
- 自动执行仍由后端禁止启用。
- Alembic 已用于管理数据库结构；启动时先执行迁移，再启动 API 和后台任务。
- 真实平台接入必须以巨量引擎官方文档、应用审核和实际授权权限为准。

## 九、技术栈

Vue 3、Element Plus、FastAPI、SQLAlchemy、Alembic、MySQL 8.4、Redis 7、Celery、Docker Compose、Nginx。

## 仓库

https://github.com/lindacheng532/qianchuan-ai-autopilot


## 十、广告流量指标口径

经营分析使用广告计划的原始累计数据：展现量、点击量、转化订单、消耗和成交金额。商品浏览量、商品点击量不作为广告展现或广告点击使用。

| 指标 | 计算口径 |
|---|---|
| CTR 点击率 | 点击量 ÷ 展现量 |
| CPM 千次展现成本（千展） | 消耗 ÷ 展现量 × 1000 |
| CPC 平均点击成本 | 消耗 ÷ 点击量 |
| CVR 转化率 | 转化订单 ÷ 点击量 |
| CPA 单次转化成本 | 消耗 ÷ 转化订单 |
| 客单价 AOV | 成交金额 ÷ 转化订单 |
| ROI | 成交金额 ÷ 消耗 |

分母为 0 时指标显示为“—”。比率指标由原始数据计算，不重复存储。

Mock 沙箱每 10 分钟推进一次模拟数据，并受广告计划每日预算上限约束；流量参数按计划 ID 稳定区分，且按中国时区设置不同时段的流量系数。以上参数仅用于验证系统流程和指标计算，不代表千川真实行业基准。历史快照每 30 分钟采集一次，分时流量图通过相邻有效快照的累计值差计算新增量；统计窗口变化、计数器回落或数据质量异常时不计算该区间增量。

真实平台接入后，必须依据官方 API 字段定义和归因口径映射原始指标，不能直接沿用 Mock 参数。
