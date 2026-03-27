from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool
from app.core.config import settings

# Prefer explicit sync DB URL, fall back to DATABASE_URL
DATABASE_URL = getattr(settings, 'DATABASE_URL_SYNC', None) or getattr(settings, 'DATABASE_URL', None)
if not DATABASE_URL:
    raise ValueError("Database URL not configured. Please set DATABASE_URL or DATABASE_URL_SYNC in your environment variables or .env file.")

# Normalize async url if provided
if DATABASE_URL.startswith("postgresql+asyncpg://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

engine = create_engine(
    DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_pre_ping=True,
)

# Test engine (no pooling) for tests
test_engine = create_engine(
    DATABASE_URL,
    echo=settings.DB_ECHO,
    poolclass=NullPool,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def close_db() -> None:
    engine.dispose()
