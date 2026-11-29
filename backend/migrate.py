"""
migrate.py — Safe additive migration for vyapaar_voice.db
==========================================================
Adds 'sku' and 'category' columns to the 'products' table if they don't
already exist. Safe to run multiple times (idempotent).

Run once from the backend/ folder:
    python migrate.py
"""

import os, sys

# Make 'app' importable
sys.path.insert(0, os.path.dirname(__file__))

from app.database import engine

COLUMNS_TO_ADD = [
    ("sku",      "VARCHAR(100)"),
    ("category", "VARCHAR(100)"),
]

def migrate():
    with engine.connect() as conn:
        # Get current columns in 'products'
        result = conn.execute(engine.dialect.has_table.__func__ and
                              __import__('sqlalchemy').text("PRAGMA table_info(products)"))
        existing_cols = {row[1] for row in result}

        for col_name, col_type in COLUMNS_TO_ADD:
            if col_name not in existing_cols:
                conn.execute(
                    __import__('sqlalchemy').text(
                        f"ALTER TABLE products ADD COLUMN {col_name} {col_type}"
                    )
                )
                print(f"  ✅ Added column: {col_name} ({col_type})")
            else:
                print(f"  ⏭  Column already exists: {col_name}")

        conn.commit()
    print("Migration complete.")

if __name__ == "__main__":
    migrate()
