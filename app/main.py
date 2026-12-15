from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import engine, Base

# সব মডেল ইমপোর্ট করলে SQLAlchemy টেবিল চিনতে পারে
from app import models  # noqa

app = FastAPI(
    title=settings.APP_NAME,
    description="PrimePool Investment Platform",
    version="1.0.0",
)


@app.on_event("startup")
def on_startup():
    """সার্ভার চালু হলে ডাটাবেস টেবিল তৈরি করে"""
    Base.metadata.create_all(bind=engine)


@app.get("/")
def root():
    return {"app": settings.APP_NAME, "status": "running"}


@app.get("/health")
def health():
    return {"status": "ok"}