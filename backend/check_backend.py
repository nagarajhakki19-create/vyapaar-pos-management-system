"""Quick backend verification script — Step 8"""
import sys
sys.path.insert(0, '.')

print("=== 1. Importing app ===")
from app.main import app
print("✅ app.main imported OK")

print("\n=== 2. API paths ===")
schema = app.openapi()
paths = sorted(schema.get('paths', {}).keys())
print(f"Total paths: {len(paths)}")
for p in paths:
    print(f"  {p}")

print("\n=== 3. DB columns ===")
from sqlalchemy import text
from app.database import engine
from app.models import Base

Base.metadata.create_all(bind=engine)
with engine.connect() as c:
    for t in ['products', 'stock_movements']:
        rows = c.execute(text(f'PRAGMA table_info({t})')).fetchall()
        cols = [r[1] for r in rows]
        print(f"{t}: {cols}")

print("\n=== 4. Checking new columns ===")
with engine.connect() as c:
    rows = c.execute(text('PRAGMA table_info(products)')).fetchall()
    cols = [r[1] for r in rows]
    for required in ['cost_price', 'low_stock_threshold']:
        status = "✅" if required in cols else "❌ MISSING"
        print(f"  products.{required}: {status}")
    rows = c.execute(text('PRAGMA table_info(stock_movements)')).fetchall()
    cols = [r[1] for r in rows]
    for required in ['movement_type', 'quantity_change', 'user_id', 'reference_id']:
        status = "✅" if required in cols else "❌ MISSING"
        print(f"  stock_movements.{required}: {status}")

print("\n✅ Backend verification complete!")
