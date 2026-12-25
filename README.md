# 千川 AI AutoPilot

面向个人自用的抖音电商广告投放监控与辅助决策系统。首期聚焦多账户、广告计划级盯盘、可配置规则和异常通知。当前版本使用 Mock 演示数据，**不会真实读取或暂停千川广告计划**。

## 一、运行前需要准备什么

推荐使用 Docker Compose 启动，前后端、数据库和 Redis 都由 Docker 自动创建，不需要在宿主机单独安装 Python、Node.js 或 MySQL。

| 必需项 | 说明 |
|---|---|
| Git | 用于下载项目代码 |
| Docker | Linux 安装 Docker Engine；Windows/macOS 可安装 Docker Desktop |
| Docker Compose v2 | 使用 `docker compose` 命令（不是旧版 `docker-compose`） |
| 可用磁盘空间 | 建议预留至少 5 GB，用于镜像、依赖和数据库数据 |
| 网络 | 首次构建需要下载 Docker 镜像和前端依赖 |

建议配置：2 核 CPU、4 GB 内存起步；长期运行建议 4 核、8 GB 内存及以上。

### 需要开放/占用的端口

| 端口 | 用途 | 访问建议 |
|---|---|---|
| 8080 | Web 管理后台 | 用户浏览器访问 |
| 8000 | FastAPI 接口和接口文档 | 开发调试使用；生产环境建议经 Nginx 统一代理 |
| 3307 | MySQL 宿主机映射端口 | 不要向公网开放 |
| 6379 | Redis 宿主机映射端口 | 不要向公网开放 |

启动前确认这些端口没有被其他程序占用。部署在云服务器/虚拟机时，安全组和系统防火墙不要把 MySQL（3307）和 Redis（6379）开放给公网。当前 Compose 文件将这些端口映射到宿主机，正式部署前还应进一步收紧端口映射和访问策略。

## 二、下载项目

在准备部署的机器上打开终端，执行：

```bash
git clone https://github.com/lindacheng532/qianchuan-ai-autopilot.git
cd qianchuan-ai-autopilot
```

如果机器没有 Git，也可以在 GitHub 仓库页面下载 ZIP，解压后进入项目根目录。

## 三、配置环境变量

在项目根目录复制环境变量模板：

```bash
cp .env.example .env
```

Windows PowerShell 可执行：

```powershell
Copy-Item .env.example .env
```

打开 `.env`，至少修改以下两项为你自己的强密码：

```dotenv
MYSQL_ROOT_PASSWORD=请替换为自己的数据库root强密码
MYSQL_PASSWORD=请替换为自己的应用数据库强密码
```

注意：
- 不要把真实密码、密钥提交到 GitHub。
- `.env` 是本机配置文件，不要发给他人。
- 当前配置中的默认密码只用于本地开发演示，不能直接用于公网或生产环境。
- 修改密码后，如果数据库数据卷已经初始化，MySQL 容器中的既有账号密码不会因为修改环境变量而自动更新。首次部署建议在启动前配置好密码。

## 四、一键构建并启动

确保当前终端位于项目根目录，执行：

```bash
docker compose up -d --build
```

这条命令会：
1. 拉取 MySQL、Redis、Python、Node.js 和 Nginx 等所需镜像。
2. 安装后端 Python 依赖。
3. 安装前端 npm 依赖并构建 Vue 页面。
4. 启动 MySQL、Redis、FastAPI 后端和前端 Nginx 容器。
5. 后端首次启动时创建当前版本所需的数据表，并写入 Mock 演示账户、计划和默认规则。

首次构建需要下载依赖，耗时取决于服务器网络和性能。等待命令执行完成后，再检查容器状态。

## 五、检查是否启动成功

查看容器：

```bash
docker compose ps
```

查看全部服务日志：

```bash
docker compose logs -f
```

只看后端日志：

```bash
docker compose logs -f backend
```

只看前端日志：

```bash
docker compose logs -f frontend
```

检查后端健康接口：

```bash
curl http://localhost:8000/api/v1/health
```

如果部署在虚拟机或云服务器上，`localhost` 指的是服务器本机。请在服务器本机执行上述命令，或将地址中的 `localhost` 替换为服务器 IP 从其他设备访问。

## 六、打开系统

启动成功后，在浏览器访问：

| 页面 | 地址 |
|---|---|
| 管理后台 | http://localhost:8080 |
| FastAPI 接口文档 | http://localhost:8000/docs |
| 健康检查 | http://localhost:8000/api/v1/health |

如果部署在虚拟机/云服务器，将 `localhost` 替换为虚拟机/服务器 IP，例如 `http://服务器IP:8080`。同时确认服务器防火墙允许访问 8080 端口。

## 七、首次进入系统后做什么

1. 打开管理后台，查看演示账户和广告计划。
2. 进入规则管理，查看默认 ROI 规则。
3. 根据需要调整轮巡间隔、统计周期、最低消耗、ROI 比较条件和阈值。
4. 调用一次规则检查，验证是否产生告警。

当前演示数据包含两个 Mock 账户和若干 Mock 计划。规则默认值如下，均作为规则配置项而不是业务代码常量：

| 参数 | 默认值 |
|---|---:|
| 轮巡间隔 | 10 分钟 |
| 统计周期 | 当天累计 |
| 最低消耗 | 100 元 |
| ROI 止损线 | 1.5 |
| ROI 判断条件 | 严格小于 |
| 触发动作 | 暂停广告计划（当前只生成告警，不实际暂停） |
| 自动执行 | 关闭 |

## 八、常用 Docker 命令

在项目根目录执行：

```bash
# 启动
docker compose up -d

# 重新构建并启动（修改代码或依赖后使用）
docker compose up -d --build

# 查看容器状态
docker compose ps

# 查看日志
docker compose logs -f

# 停止并删除容器（数据库数据卷保留）
docker compose down

# 重启服务
docker compose restart

# 仅重启后端
docker compose restart backend
```

如果要彻底删除数据库和 Redis 的持久化数据，可执行：

```bash
docker compose down -v
```

**警告：** `docker compose down -v` 会删除项目数据库和 Redis 数据卷，演示数据及后续保存的数据都会丢失。不要在需要保留数据时执行。

## 九、常见问题排查

### 1. 页面打不开

- 执行 `docker compose ps`，确认 frontend 容器状态为运行中。
- 查看日志：`docker compose logs frontend`。
- 检查宿主机 8080 端口是否被占用。
- 如果从其他电脑访问，检查虚拟机网络模式、云服务器安全组和系统防火墙。

### 2. 页面能打开，但接口报错

- 检查后端：`docker compose logs -f backend`。
- 检查健康接口：`curl http://localhost:8000/api/v1/health`。
- 确认 MySQL 和 Redis 容器已启动：`docker compose ps`。

### 3. 后端提示数据库连接失败

- 确认 MySQL 容器已通过健康检查。
- 查看 MySQL 日志：`docker compose logs -f mysql`。
- 检查根目录 `.env` 中的数据库密码是否与首次初始化时一致。
- 如果修改过已有数据库的密码，需要同步更新 MySQL 内部用户密码，不能只修改 `.env`。

### 4. 构建失败或依赖下载超时

- 检查服务器能否访问 Docker 镜像仓库和 npm/PyPI 软件源。
- 查看完整错误：`docker compose logs --no-color`。
- 修复网络或依赖问题后重新执行：`docker compose up -d --build`。

### 5. 修改代码后页面没有变化

重新构建对应服务：

```bash
docker compose up -d --build frontend
# 或者
docker compose up -d --build backend
```

## 十、当前版本功能边界

当前仓库仍处于开发阶段。请特别注意：

- 当前 Compose 实际启动的服务为前端、FastAPI 后端、MySQL 和 Redis；Celery Worker / Beat 尚未加入当前 Compose 启动流程，不要把当前版本当作已具备后台自动定时轮巡的版本。
- 后端启动时使用 SQLAlchemy `create_all` 创建缺失的数据表；Alembic 迁移流程尚未完成，后续版本会补齐。
- 当前规则检查通过接口手动触发，只生成告警，不会调用千川接口，也不会暂停广告计划。
- 当前账户、计划和报表数据为 Mock 演示数据，不是真实千川账户数据。
- 自动执行开关在当前开发阶段被后端禁止启用。
- 尚未接入真实千川官方 API。需要先确认巨量引擎官方开发者资质、应用审核和具体接口权限，再按获批范围接入。
- 当前 README 的启动步骤是基于现有 Docker 配置编写；每次版本更新后应以实际代码和部署验证结果为准。

## 十一、当前技术栈

| 层次 | 技术 |
|---|---|
| 前端 | Vue 3、Element Plus、ECharts、Vite |
| 后端 API | Python 3.12、FastAPI |
| 数据库 | MySQL 8.4 |
| 缓存 | Redis 7 |
| ORM | SQLAlchemy |
| 异步任务依赖 | Celery（当前尚未接入 Compose 启动流程） |
| 数据库迁移依赖 | Alembic（迁移流程尚未完成） |
| 部署 | Docker Compose、Nginx |

## 十二、项目安全原则

- 不模拟平台登录，不绕过验证码，不使用来源不明的第三方投放接口。
- 真实数据读取和投放操作以巨量引擎官方文档及实际获批权限为准。
- 数据缺失、过期、归因不完整或计划状态未知时，只告警，不自动暂停。
- 已暂停计划不重复调用；人工暂停的计划不得被系统擅自恢复或重复干预。
- 真实执行前必须重新读取计划状态并验证账户授权、规则版本和数据时效。
- 真实操作需要计划级锁、幂等控制、执行后状态确认和操作审计。
- 默认关闭自动执行；先完成 Mock 闭环，再进行官方 API 只读验证和人工确认操作。

## 十三、开发阶段

### Phase 1：基础工程与 Mock 闭环
- 初始化前后端工程与 Docker Compose。
- 建立数据库模型和迁移机制。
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

## 仓库地址

https://github.com/lindacheng532/qianchuan-ai-autopilot
