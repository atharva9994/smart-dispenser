"""
Database session factory and dependency helpers.

Usage (FastAPI dependency):
    from app.db.session import get_db
    def my_route(db: Session = Depends(get_db)): ...

Usage (script / service):
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        ...
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,       # drops stale connections before use
    pool_size=5,
    max_overflow=10,
    echo=False,               # set True for SQL query logging during dev
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# ── FastAPI dependency ────────────────────────────────────────────────────────

def get_db() -> Generator[Session, None, None]:
    """Yield a database session and guarantee it is closed afterwards."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ── Context-manager helper for non-FastAPI code ───────────────────────────────

@contextmanager
def db_session() -> Generator[Session, None, None]:
    """Context manager for use in services / scripts outside FastAPI."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_connection() -> bool:
    """Return True if the database is reachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Database connection check failed: %s", exc)
        return False
