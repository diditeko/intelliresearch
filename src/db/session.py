"""
Database Session Management

Provides async SQLAlchemy engine + session factory.
Supports PostgreSQL (production) and SQLite (local dev) via DATABASE_URL env var.

Usage:
    # FastAPI dependency
    async def get_db():
        async with AsyncSessionLocal() as session:
            yield session

    # Script / background task
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ResearchSession))
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine configuration
# ---------------------------------------------------------------------------

def _build_database_url() -> str:
    """
    Resolve DATABASE_URL from environment.

    Priority:
    1. DATABASE_URL env var (full async URL, e.g. postgresql+asyncpg://...)
    2. POSTGRES_* individual vars (assembled into asyncpg URL)
    3. Fallback: SQLite local file for development
    """
    url = os.getenv("DATABASE_URL", "")

    # If provided as sync postgres URL, convert to async driver
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)

    if url:
        return url

    # Try to assemble from individual vars
    pg_host = os.getenv("POSTGRES_HOST")
    if pg_host:
        pg_user = os.getenv("POSTGRES_USER", "postgres")
        pg_pass = os.getenv("POSTGRES_PASSWORD", "")
        pg_db = os.getenv("POSTGRES_DB", "intelliresearch")
        pg_port = os.getenv("POSTGRES_PORT", "5432")
        return f"postgresql+asyncpg://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}"

    # Local dev fallback — SQLite
    db_path = os.getenv("SQLITE_PATH", "data/intelliresearch.db")
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    logger.warning(
        f"DATABASE_URL not set. Using SQLite at '{db_path}'. "
        "Set DATABASE_URL for PostgreSQL in production."
    )
    return f"sqlite+aiosqlite:///{db_path}"


DATABASE_URL = _build_database_url()

# Engine kwargs differ by backend
_is_sqlite = DATABASE_URL.startswith("sqlite")

_engine_kwargs = {
    "echo": os.getenv("DB_ECHO", "false").lower() == "true",
}

if _is_sqlite:
    # SQLite needs connect_args and StaticPool for async
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
    _engine_kwargs["poolclass"] = StaticPool
else:
    # PostgreSQL connection pool settings
    _engine_kwargs["pool_size"] = int(os.getenv("DB_POOL_SIZE", "5"))
    _engine_kwargs["max_overflow"] = int(os.getenv("DB_MAX_OVERFLOW", "10"))
    _engine_kwargs["pool_pre_ping"] = True

engine: AsyncEngine = create_async_engine(DATABASE_URL, **_engine_kwargs)

# Session factory — use this everywhere instead of creating engines manually
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)

logger.info(f"Database engine created: {DATABASE_URL.split('@')[-1]}")  # hide credentials


# ---------------------------------------------------------------------------
# Declarative base — all models inherit from this
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    """Shared declarative base for all ORM models"""
    pass


# ---------------------------------------------------------------------------
# Lifecycle helpers
# ---------------------------------------------------------------------------

async def create_all_tables() -> None:
    """
    Create all tables defined in models (idempotent).
    Call once at application startup.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created (or already exist)")


async def drop_all_tables() -> None:
    """
    Drop all tables. Use only in tests or migrations.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("All database tables dropped")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an async DB session.

    Example:
        @router.get("/sessions")
        async def list_sessions(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Async context manager for scripts and background tasks.

    Example:
        async with db_session() as db:
            sessions = await crud.get_sessions(db)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
