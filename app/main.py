from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import engine, Base, SessionLocal
from app import models  # noqa
from app.routers import auth, user, deposit, withdraw, admin, pages


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_admin()
    seed_pools()
    yield


def seed_admin():
    from app.utils import hash_password
    db = SessionLocal()
    try:
        existing = db.query(models.User).filter(
            models.User.email == settings.ADMIN_EMAIL.lower()
        ).first()
        if not existing:
            admin_user = models.User(
                name="Administrator",
                email=settings.ADMIN_EMAIL.lower(),
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                is_email_verified=True,
                is_admin=True,
                status=models.UserStatus.active,
            )
            db.add(admin_user)
            db.commit()
            print(f"[SEED] Admin created: {settings.ADMIN_EMAIL}")
        else:
            print(f"[SEED] Admin already exists: {existing.email}")
    finally:
        db.close()


def seed_pools():
    db = SessionLocal()
    try:
        if db.query(models.Pool).count() == 0:
            for i, name in enumerate(["Pool A", "Pool B", "Pool C"], start=1):
                db.add(models.Pool(
                    name=name,
                    daily_percent=0.0,
                    min_invest=10.0,
                    max_invest=5000.0,
                    order=i,
                ))
            db.commit()
            print("[SEED] 3 pools created")
        else:
            print("[SEED] Pools already exist")
    finally:
        db.close()


app = FastAPI(
    title=settings.APP_NAME,
    description="PrimePool Investment Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files (CSS/JS/ইমেজ)
static_dir = Path(__file__).resolve().parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Routers
app.include_router(auth.router)
app.include_router(user.router)
app.include_router(deposit.router)
app.include_router(withdraw.router)
app.include_router(admin.router)
app.include_router(pages.router)


@app.get("/health")
def health():
    return {"status": "ok"}