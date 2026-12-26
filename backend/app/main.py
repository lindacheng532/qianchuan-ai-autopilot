from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.accounts import router as accounts_router
from app.api.analytics import router as analytics_router
from app.api.alerts import router as alerts_router
from app.api.health import router as health_router
from app.api.diagnostics import router as diagnostics_router
from app.api.delivery import router as delivery_router
from app.api.delivery_workflow import router as delivery_workflow_router
from app.api.monitor import router as monitor_router
from app.api.operation_logs import router as operation_logs_router
from app.api.plans import router as plans_router
from app.api.products import router as products_router
from app.api.rules import router as rules_router
from app.core.config import settings
from app.db.session import SessionLocal
from app.services.bootstrap.seed import seed_demo_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Schema changes are applied by the one-shot Alembic migration service before app startup.
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="千川 AI AutoPilot（开发阶段使用 Mock 数据）",
    lifespan=lifespan,
)

origins = [item.strip() for item in settings.cors_origins.split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (health_router, accounts_router, plans_router, products_router, rules_router, alerts_router, monitor_router, operation_logs_router, diagnostics_router, analytics_router, delivery_router, delivery_workflow_router):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/")
def root():
    return {"name": settings.app_name, "docs": "/docs", "mode": "mock"}
