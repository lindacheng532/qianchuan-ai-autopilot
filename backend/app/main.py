from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.accounts import router as accounts_router
from app.api.alerts import router as alerts_router
from app.api.health import router as health_router
from app.api.monitor import router as monitor_router
from app.api.plans import router as plans_router
from app.api.rules import router as rules_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app import models  # noqa: F401 - registers SQLAlchemy models
from app.services.seed import seed_demo_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Development bootstrap. Alembic migrations will replace create_all in a later step.
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="个人自用的千川广告计划监控与辅助决策系统（开发阶段使用 Mock 数据）",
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

for router in (health_router, accounts_router, plans_router, rules_router, alerts_router, monitor_router):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/")
def root():
    return {"name": settings.app_name, "docs": "/docs", "mode": "mock"}
