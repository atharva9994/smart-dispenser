"""
Creates all tables defined in the ORM models against the configured database.

Usage:
    python -m app.db.init_db

This is a convenience script for local development.
For production, prefer the SQL files: schema.sql → seed.sql.
"""

import logging

from app.db.session import engine, check_connection
from app.models import Base  # side-effect: registers all model metadata

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db() -> None:
    if not check_connection():
        logger.error("Cannot reach database. Check .env and that PostgreSQL is running.")
        raise SystemExit(1)

    logger.info("Creating tables …")
    Base.metadata.create_all(bind=engine)
    logger.info("All tables created successfully.")


if __name__ == "__main__":
    init_db()
