"""FastAPI 应用入口。"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.auth_routes import admin_router, router as auth_router
from app.api.competitor_routes import router as competitor_router
from app.api.onboarding_routes import router as onboarding_router
from app.api.patchkit_routes import router as patchkit_router
from app.api.routes import router
from app.api.seo_routes import router as seo_router
from app.database import Base, engine, SessionLocal
from app.models import MonitorReport, MonitorTask, User  # noqa: F401 确保建表
from app.services.auth import SIGNUP_BONUS, hash_password, verify_password

app = FastAPI(
    title="GEO 监测量化模拟系统",
    description="基于 SHEEP 五维框架（参照 SheepGEO 模板）的生成式引擎优化监测与量化平台",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(onboarding_router)
app.include_router(competitor_router)
app.include_router(patchkit_router)
app.include_router(seo_router)

# 默认管理员：admin / 123456（可用 GEO_ADMIN_PASSWORD 覆盖）
ADMIN_USERNAME = os.environ.get("GEO_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("GEO_ADMIN_PASSWORD", "123456")
LEGACY_ADMIN_PASSWORD = "admin123"


@app.on_event("startup")
def init_db():
    Base.metadata.create_all(bind=engine)
    # 轻量迁移：给已存在的库补上后加的列（PostgreSQL 支持 IF NOT EXISTS）
    with engine.begin() as conn:
        for ddl in (
            "ALTER TABLE monitor_tasks ADD COLUMN IF NOT EXISTS hint VARCHAR(200)",
            "ALTER TABLE monitor_reports ADD COLUMN IF NOT EXISTS eeat JSON",
            "ALTER TABLE monitor_tasks ADD COLUMN IF NOT EXISTS user_id INTEGER",
            "ALTER TABLE monitor_reports ADD COLUMN IF NOT EXISTS prediction JSON",
            "ALTER TABLE competitor_compares ADD COLUMN IF NOT EXISTS source VARCHAR(16) DEFAULT 'manual'",
            """CREATE TABLE IF NOT EXISTS seo_checks (
                id SERIAL PRIMARY KEY,
                report_id INTEGER NOT NULL REFERENCES monitor_reports(id) ON DELETE CASCADE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                status VARCHAR(16) NOT NULL DEFAULT 'pending',
                percent INTEGER NOT NULL DEFAULT 0,
                message VARCHAR(500) DEFAULT '',
                result JSON, error VARCHAR(500),
                created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP DEFAULT NOW()
            )""",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS company_name VARCHAR(200)",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS business VARCHAR(500)",
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarded BOOLEAN DEFAULT FALSE",
        ):
            try:
                conn.execute(text(ddl))
            except Exception:  # 非 PostgreSQL 或列已存在
                pass
    _ensure_default_admin()


def _ensure_default_admin():
    """保证存在 admin 管理员账号（admin / 123456），额度无限。"""
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == ADMIN_USERNAME).first()
        if not admin:
            db.add(User(username=ADMIN_USERNAME,
                        password_hash=hash_password(ADMIN_PASSWORD),
                        role="admin", token_balance=0, onboarded=True))
            db.commit()
            return
        # 历史版本的默认密码 admin123 自动迁移到新默认密码
        if verify_password(LEGACY_ADMIN_PASSWORD, admin.password_hash):
            admin.password_hash = hash_password(ADMIN_PASSWORD)
        admin.role = "admin"
        admin.is_active = True
        admin.onboarded = True
        db.commit()
    finally:
        db.close()


@app.get("/")
def root():
    return {"service": "GEO Monitor", "docs": "/docs"}
