# 商品中心后端开发文档

## 1. 本期范围

本期基于数据库迁移 `0005_product_center_foundation` 开发商品中心后端服务，包含：

- 店铺基本信息管理；
- 商品基本信息管理；
- 店铺与商品的关联、解绑和重新上架；
- 商品与多个千川广告账户的关联；
- 商品成本版本管理和有效期重叠校验；
- 对应 API、Pydantic Schema、Service 和自动化测试。

本期不包含前端页面、千川开放平台真实数据同步、订单/退款同步、利润计算、AI 商品评估和真实广告投放操作。当前创建的数据默认标记为 Mock，不能据此认定已接入真实平台。

## 2. 模块结构

| 路径 | 职责 |
|---|---|
| `app/api/products.py` | HTTP 路由、参数入口、状态码和事务提交 |
| `app/schemas/products.py` | 请求/响应模型及字段校验 |
| `app/services/product_center.py` | 店铺、商品、关联和成本版本业务规则 |
| `app/models/products.py` | SQLAlchemy 商品中心数据模型（本期不改表结构） |
| `tests/test_product_center.py` | 商品中心接口函数和业务规则测试 |
| `tests/test_product_center_api_integration.py` | 通过 FastAPI TestClient 验证完整 HTTP + SQLite 业务流程 |

依赖方向：API → Schema / Service → Model / Database。Service 不依赖 FastAPI Request。

## 3. API 一览

统一前缀：`/api/v1`。

### 店铺

| Method | Path | 说明 |
|---|---|---|
| GET | `/stores` | 店铺列表；支持 platform、status、search、offset、limit |
| POST | `/stores` | 创建店铺 |
| GET | `/stores/{store_id}` | 店铺详情 |
| PATCH | `/stores/{store_id}` | 修改店铺名称或状态 |
| GET | `/stores/{store_id}/products` | 查询店铺商品及商品信息 |
| POST | `/stores/{store_id}/products/{product_id}` | 关联/重新上架商品 |
| DELETE | `/stores/{store_id}/products/{product_id}` | 下架关联（软解绑，保留历史记录） |

### 商品

| Method | Path | 说明 |
|---|---|---|
| GET | `/products` | 商品列表；支持 platform、status、store_id、account_id、search、offset、limit |
| POST | `/products` | 创建商品 |
| GET | `/products/{product_id}` | 商品详情 |
| PATCH | `/products/{product_id}` | 修改商品名称、编码、类目、状态、封面 |
| GET | `/products/{product_id}/stores` | 查询商品关联店铺 |
| GET | `/products/{product_id}/accounts` | 查询商品关联广告账户 |
| POST | `/products/{product_id}/accounts/{account_id}` | 关联商品与广告账户 |
| DELETE | `/products/{product_id}/accounts/{account_id}` | 停用商品与广告账户关联 |

### 成本版本

| Method | Path | 说明 |
|---|---|---|
| GET | `/products/{product_id}/costs` | 查询成本版本；可用 `effective_at` 查询指定时点生效版本 |
| POST | `/products/{product_id}/costs` | 新增成本版本 |

成本版本不提供 PUT/DELETE，避免直接覆盖历史成本。新增版本时系统分配递增版本号。

## 4. 关键业务规则

### 4.1 外部编号唯一

店铺按 `(platform, external_store_id)` 唯一；商品按 `(platform, external_product_id)` 唯一。重复数据返回 HTTP 409。

### 4.2 店铺商品关联

- 同一店铺与商品最多保留一条关联记录。
- 只有 ACTIVE 店铺和 ACTIVE 商品允许新建关联。
- 已存在 ACTIVE 关联时重复关联返回 409。
- DELETE 不物理删除记录，而是将 `listing_status` 改为 INACTIVE 并记录 `unlisted_at`，以保留历史快照引用。
- 对 INACTIVE 关联再次 POST 会复用原记录并重新激活，不创建重复行。

### 4.3 广告账户商品关联

- 同一商品可关联多个广告账户。
- 同一广告账户与商品组合唯一。
- 只允许 ACTIVE 商品和 ACTIVE 广告账户建立新关联。
- DELETE 将关联状态置为 INACTIVE，不物理删除；重新 POST 可重新激活。
- 关联记录保留首次/最近推广时间字段。

### 4.4 成本版本和有效期

有效期按左闭右开区间处理：`[effective_from, effective_to)`；`effective_to = NULL` 表示没有结束时间。

- 成本金额不能为负，佣金比例必须在 0 到 1 之间。
- 版本号由服务端按商品维度自动递增。
- 新版本晚于当前未结束版本开始时间时，服务会将旧版本的 `effective_to` 自动设为新版本的 `effective_from`。
- 插入历史版本时，如果与任一已有版本有效期重叠，返回 HTTP 409。
- MySQL 下先锁定商品主记录，再读取成本版本并分配版本号，减少并发写入冲突。
- 成本版本只新增、不直接编辑或删除；更正成本应新增后续版本。

### 4.5 状态与 Mock

- 店铺/商品状态：ACTIVE、INACTIVE。
- 店铺商品上架状态：ACTIVE、INACTIVE。
- 商品/店铺/关联记录沿用数据库的 `is_mock` 标记；本期不接入外部平台。
- 本期没有任何真实千川暂停、恢复、预算、出价或定向操作。

## 5. 错误响应

| HTTP | 场景 |
|---|---|
| 404 | 店铺、商品、广告账户或关联记录不存在 |
| 409 | 外部编号重复、重复关联、成本有效期重叠 |
| 422 | 参数不合法、停用对象不允许建立新关联 |
| 201 | 创建成功 |
| 200 | 查询或更新成功 |

错误响应遵循 FastAPI 格式：`{"detail": "错误说明"}`。

## 6. 示例

创建商品：

```http
POST /api/v1/products
Content-Type: application/json

{
  "platform": "QIANCHUAN",
  "external_product_id": "SKU-10001",
  "product_name": "家居收纳盒",
  "product_code": "BOX-001",
  "category": "家居收纳",
  "is_mock": true
}
```

关联广告账户：

```http
POST /api/v1/products/1/accounts/2
```

新增成本版本：

```http
POST /api/v1/products/1/costs
Content-Type: application/json

{
  "purchase_cost": "20.00",
  "packaging_cost": "1.50",
  "shipping_cost": "3.00",
  "platform_commission_rate": "0.05000",
  "other_cost": "0.50",
  "effective_from": "2026-12-26T00:00:00",
  "change_reason": "首次录入成本"
}
```

## 7. 本地开发与测试

在仓库根目录执行：

```powershell
docker compose build backend
docker compose run --rm --no-deps -v "$PWD/backend:/app" backend sh -c "pip install -r requirements-dev.txt && python -m pytest -q"
```

商品中心端到端集成测试已纳入默认 pytest 收集范围，无需单独启动服务或手工创建测试数据。它使用独立 SQLite 测试库，通过真实 FastAPI 路由验证店铺/商品创建与查询、重复关联冲突、下架/重新上架、成本版本历史、指定时点查询和重叠区间拦截。测试结束后 SQLite 测试库自动销毁，不会修改本地 MySQL 中的业务数据。上述 pytest 命令会同时运行单元测试和该集成测试。

API 服务更新后可执行：

```powershell
docker compose up -d --build backend
```

Swagger 文档：`http://localhost:8000/docs`。

本期不新增数据库表、不新增 Alembic 迁移；启动前应确认数据库版本已达到 `0005_product_center_foundation`。

## 8. 后续事项

- 前端商品管理模块；
- 千川店铺、商品、广告账户数据同步适配器；
- 商品经营指标快照采集；
- 成本有效期和订单/退款口径的业务确认；
- 商品贡献利润计算；
- 商品投放策略与 AI 评估。

上述事项不属于本期交付。
