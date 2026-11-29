"""
app/database.py — SQLAlchemy 2.x engine, session and Base
==========================================================

What this module provides
--------------------------
  engine        — SQLAlchemy Engine connected to the SQLite file from .env
  SessionLocal  — Session factory (call SessionLocal() to get a session)
  Base          — Declarative base; every ORM model inherits from this
  get_db()      — FastAPI dependency that opens/closes a DB session per request

Configuration
-------------
  DATABASE_URL is read from backend/.env via app.config.settings.
  Example value:  sqlite:///./vyapaarvoice.db

SQLite-specific settings
------------------------
  check_same_thread=False
      SQLite's default is to only allow the creating thread to use a connection.
      FastAPI uses a thread pool, so we disable this restriction safely because
      SQLAlchemy's session-per-request pattern ensures no two requests share
      the same Session object.

  pool_pre_ping=True
      Before handing a connection to a request, SQLAlchemy sends a lightweight
      "SELECT 1" to verify the connection is still alive.  Prevents stale-
      connection errors after the process has been idle.
"""

from __future__ import annotations

import logging
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

log = logging.getLogger(__name__)

# ── 1. Build the engine ────────────────────────────────────────────────────────
# settings.DATABASE_URL is validated in config.py (rejects PostgreSQL URLs).
# settings.DB_ECHO is True only when DB_ECHO=true is set in .env (debug mode).

try:
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False},   # required for SQLite
        pool_pre_ping=True,                           # detect stale connections
        echo=settings.DB_ECHO,                        # log SQL when debugging
    )
    log.info("SQLAlchemy engine created → %s", settings.DATABASE_URL)
except Exception as exc:
    log.critical("Failed to create database engine: %s", exc)
    raise


# ── 2. Enable WAL mode for better concurrent read performance (SQLite only) ────
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _connection_record):
    """
    WAL (Write-Ahead Logging) lets readers and writers work simultaneously
    without blocking each other — especially useful during development when
    you open the DB file with a tool like DB Browser while the server runs.
    """
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")   # enforce FK constraints
    cursor.close()


# ── 3. Session factory ─────────────────────────────────────────────────────────
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,   # explicit commits only
    autoflush=False,    # flush manually before queries when needed
    expire_on_commit=False,  # keep ORM objects usable after commit
)


# ── 4. Declarative Base (SQLAlchemy 2.x style) ────────────────────────────────
# All ORM models inherit from Base so SQLAlchemy can discover their tables.
# Using orm.DeclarativeBase (not the deprecated ext.declarative.declarative_base).
class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.

    Usage:
        from app.database import Base

        class Product(Base):
            __tablename__ = "products"
            id = mapped_column(Integer, primary_key=True)
            ...
    """
    pass


# ── 5. FastAPI dependency ──────────────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    """
    Yield a database session for a single HTTP request, then close it.

    Usage in a FastAPI route:
        from fastapi import Depends
        from app.database import get_db

        @router.get("/items")
        def list_items(db: Session = Depends(get_db)):
            return db.query(Item).all()

    The session is always closed in the finally block — even when the route
    raises an exception — so connections are never leaked.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ── 6. Connectivity probe (used by /api/health/db) ────────────────────────────
def check_db_connection() -> dict:
    """
    Open a temporary connection and run a trivial query to confirm the database
    file is reachable and readable.

    Returns:
        {
          "status":    "ok" | "error",
          "db_url":    "sqlite:///./vyapaarvoice.db",
          "db_file":   "/absolute/path/to/vyapaarvoice.db",
          "message":   "Connected successfully" | "<error text>",
        }
    """
    result = {
        "db_url":  settings.DATABASE_URL,
        "db_file": settings.DB_FILE_PATH,
    }
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        result["status"]  = "ok"
        result["message"] = "Connected successfully"
    except Exception as exc:
        result["status"]  = "error"
        result["message"] = str(exc)
    return result
