"""Async and Sync SQLAlchemy 2.x database engines and session management."""

from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base for all ChurnIQ ORM models."""


def _is_sqlite(url: str) -> bool:
    return url.startswith("sqlite")


async_connect_args = {"check_same_thread": False} if _is_sqlite(settings.DATABASE_URL) else {}
sync_connect_args = {"check_same_thread": False} if _is_sqlite(settings.SYNC_DATABASE_URL) else {}

async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    connect_args=async_connect_args,
    pool_pre_ping=True,
)

sync_engine = create_engine(
    settings.SYNC_DATABASE_URL,
    echo=settings.DEBUG,
    connect_args=sync_connect_args,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    class_=Session,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


def get_sync_db() -> Generator[Session, None, None]:
    """Context/generator yielding a synchronous session for Celery & ML tasks."""
    session = SyncSessionLocal()
    try:
        yield session
    finally:
        session.close()
