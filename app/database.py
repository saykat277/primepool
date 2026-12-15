from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

# Render-এ PostgreSQL URL "postgres://" দেয়, কিন্তু SQLAlchemy চায় "postgresql://"
database_url = settings.DATABASE_URL
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    pool_recycle=300,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency: প্রতিটা রিকুয়েস্টে ডাটাবেস সেশন দেয়"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()