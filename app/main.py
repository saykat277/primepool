from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base, SessionLocal

# সব মডেল ইমপোর্ট করলে SQLAlchemy টেবিল চিনতে পারে
from app import models  # noqa
from app.routers import auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    Base.metadata.create_all(bind=engine)
    seed_admin()
    yield
    # --- Shutdown ---


def seed_admin():
    """প্রথমবার চালু হলে এডমিন অ্যাকাউন্ট তৈরি করে"""
    from app.utils import hash_password

    db = SessionLocal()
    try:
        existing = db.query(models.User).filter(
            models.User.email == settings.ADMIN_EMAIL.lower()
        ).first()
        if not existing:
            admin = models.User(
                name="Administrator",
                email=settings.ADMIN_EMAIL.lower(),
                password_hash=hash_password(settings.ADMIN_PASSWORD),
                is_email_verified=True,
                is_admin=True,
                status=models.UserStatus.active,
            )
            db.add(admin)
            db.commit()
            print(f"[SEED] Admin created: {settings.ADMIN_EMAIL}")
        else:
            print(f"[SEED] Admin already exists: {existing.email}")
    finally:
        db.close()


app = FastAPI(
    title=settings.APP_NAME,
    description="PrimePool Investment Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS (ভবিষ্যতে Mini App / blogspot থেকে কল করার জন্য)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)


@app.get("/")
def root():
    return {"app": settings.APP_NAME, "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok"}