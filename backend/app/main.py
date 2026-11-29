"""
app/main.py — FastAPI application entry point for VyapaarVoice POS
==================================================================
Version 0.3.0 — SQLite env-driven configuration + /api/health/db
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config   import settings
from app.database import engine, Base
from app.routers  import products, sales
from app.routers  import health as health_router
from app.routers  import inventory as inventory_router  # Step 8
from app.routers  import dashboard as dashboard_router  # Step 10

log = logging.getLogger(__name__)


# ── Startup / shutdown ──────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup:
      • Create database tables (IF NOT EXISTS) so the app works out-of-the-box.
      • Run additive column migrations for tables created in earlier steps.
      • Log the resolved database file path.

    Note on Alembic:
      When you introduce Alembic migrations, replace `Base.metadata.create_all`
      with `alembic upgrade head` and remove _safe_add_columns().
      The engine and Base here are already structured for Alembic compatibility:
      Alembic reads env.py → imports Base → discovers all models automatically.
    """
    log.info("🗄  Database file: %s", settings.DB_FILE_PATH)

    # Create tables that don't exist yet (safe; uses CREATE TABLE IF NOT EXISTS)
    Base.metadata.create_all(bind=engine)

    # Additive column migrations (keeps existing data intact)
    _safe_add_columns()

    log.info("✅ Database tables created / verified.")
    yield
    log.info("👋 Server shutting down.")


def _safe_add_columns() -> None:
    """
    Add columns introduced in later steps to tables that already exist.
    Safe to call on every startup — skips columns that already exist.

    When you switch to Alembic, delete this function and use migration scripts.
    """
    migrations: dict[str, list[tuple[str, str]]] = {
        "products": [
            ("sku",                 "VARCHAR(100)"),
            ("category",            "VARCHAR(100)"),
            ("cost_price",          "FLOAT DEFAULT 0.0"),          # Step 8
            ("low_stock_threshold", "INTEGER DEFAULT 10"),          # Step 8
        ],
        "sales": [
            ("customer_name",   "VARCHAR(200)"),
            ("subtotal",        "FLOAT DEFAULT 0.0"),
            ("discount",        "FLOAT DEFAULT 0.0"),
            ("payment_method",  "VARCHAR(50) DEFAULT 'Cash'"),
            ("idempotency_key", "VARCHAR(100)"),  # Step 7: duplicate checkout prevention
        ],
        "sale_items": [
            ("product_name", "VARCHAR(200) DEFAULT ''"),
            ("product_sku",  "VARCHAR(100)"),
            ("line_total",   "FLOAT DEFAULT 0.0"),
        ],
        "stock_movements": [
            ("movement_type",   "VARCHAR(30)"),   # Step 8
            ("quantity_change", "FLOAT"),          # Step 8 (signed)
            ("user_id",         "INTEGER"),        # Step 8 (future auth)
            ("reference_id",    "VARCHAR(100)"),   # Step 8
        ],
    }

    with engine.connect() as conn:
        for table, columns in migrations.items():
            existing_rows = conn.execute(text(f"PRAGMA table_info({table})"))
            existing = {row[1] for row in existing_rows}
            for col_name, col_def in columns:
                if col_name not in existing:
                    conn.execute(text(
                        f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"
                    ))
                    log.info("  ➕ Migrated: %s.%s", table, col_name)
        conn.commit()


# ── FastAPI app ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="VyapaarVoice POS API",
    description=(
        "Backend for VyapaarVoice — a manual billing and retail management system "
        "for small retail shops.  Built with FastAPI + SQLite."
    ),
    version="0.3.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ────────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],   # Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ─────────────────────────────────────────────────────────────────────
app.include_router(health_router.router)
app.include_router(products.router)
app.include_router(sales.router)
app.include_router(inventory_router.router)   # Step 8
app.include_router(dashboard_router.router)   # Step 10

# ── Root ────────────────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
def root():
    return {"message": "Welcome to VyapaarVoice API. Visit /docs for Swagger UI."}
