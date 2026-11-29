"""
app/routers/health.py — Health check endpoints
===============================================

GET  /api/health        → lightweight liveness probe (no DB hit)
GET  /api/health/db     → readiness probe (verifies actual DB connectivity)
"""

from fastapi import APIRouter
from app.database import check_db_connection

router = APIRouter(prefix="/api/health", tags=["Health"])


@router.get(
    "",
    summary="Liveness check",
    description="Returns 200 immediately — confirms the FastAPI process is alive.",
)
def health_liveness():
    """
    Liveness endpoint.
    Does NOT touch the database — succeeds even if the DB is unreachable.
    Use this for load-balancer / uptime checks.
    """
    return {
        "status":  "ok",
        "message": "VyapaarVoice POS backend is running 🚀",
    }


@router.get(
    "/db",
    summary="Database readiness check",
    description=(
        "Opens a real connection to SQLite and runs SELECT 1. "
        "Returns the database URL and file path so you can confirm "
        "which file is in use."
    ),
)
def health_db():
    """
    Readiness / DB-connectivity endpoint.

    Response fields
    ---------------
    status    — "ok" if the database is reachable, "error" otherwise
    db_url    — the SQLAlchemy URL (from DATABASE_URL in .env)
    db_file   — resolved absolute path to the SQLite file
    message   — "Connected successfully" or the exception text
    """
    return check_db_connection()
