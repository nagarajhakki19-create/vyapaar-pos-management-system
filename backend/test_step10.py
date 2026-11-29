"""
test_step10.py – Stage 10 Dashboard API tests
Uses direct function calls + in-memory SQLite (no TestClient / no network).
Pattern: same as test_step8_direct.py and test_step9.py.
"""
import os
import sys
import types
import uuid
from datetime import date, datetime, timedelta

# ── MUST set env vars before any app import ──────────────────────────────────
os.environ["DATABASE_URL"] = "sqlite://"   # in-memory, single-connection

sys.path.insert(0, ".")

import sqlalchemy as sa
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# ── Create in-memory engine + schema ─────────────────────────────────────────
engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Patch app.database BEFORE importing routers
import app.database as _db_module
_db_module.engine       = engine
_db_module.SessionLocal = SessionLocal

from app.models import Base, Product, Sale, SaleItem, StockMovement

Base.metadata.create_all(bind=engine)

# ── Import dashboard functions ────────────────────────────────────────────────
from app.routers.dashboard import (
    get_dashboard_summary,
    get_sales_trend,
    get_top_products,
    get_recent_sales,
)

# ── Test infrastructure ───────────────────────────────────────────────────────
PASS = 0
FAIL = 0

def ok(name):
    global PASS
    PASS += 1
    print(f"  ✅  {name}")

def fail(name, reason):
    global FAIL
    FAIL += 1
    print(f"  ❌  {name}: {reason}")

def db_session():
    """Context manager — yields a live session."""
    class CM:
        def __enter__(self):
            self.sess = SessionLocal()
            return self.sess
        def __exit__(self, *a):
            self.sess.close()
    return CM()

def direct_db():
    """Simple generator that yields exactly one session (for Depends())."""
    sess = SessionLocal()
    try:
        yield sess
    finally:
        sess.close()

def call(fn):
    """Call a router function that depends on a DB session."""
    gen = direct_db()
    db  = next(gen)
    try:
        return fn(db)
    finally:
        try: next(gen)
        except StopIteration: pass

# ── Seed helpers ──────────────────────────────────────────────────────────────
def _clear(sess):
    sess.query(SaleItem).delete()
    sess.query(StockMovement).delete()
    sess.query(Sale).delete()
    sess.query(Product).delete()
    sess.commit()

def _product(sess, name="TestProd", sku=None, price=100.0, qty=50, threshold=5):
    p = Product(
        name=name,
        sku=sku or f"SKU-{name[:4].upper()}",
        price=price,
        cost_price=50.0,
        quantity=qty,                  # real column name
        low_stock_threshold=threshold,
        # no is_active column in this model
    )
    sess.add(p)
    sess.commit()
    sess.refresh(p)
    return p

def _sale(sess, product, qty=2, amount=200.0, status="completed", days_ago=0):
    dt = datetime.now() - timedelta(days=days_ago)
    s = Sale(
        total_amount=amount,
        subtotal=amount,
        discount=0,
        payment_method="Cash",
        # Sale model has no status column
        created_at=dt,
        idempotency_key=str(uuid.uuid4())
    )
    sess.add(s)
    sess.flush()
    si = SaleItem(
        sale_id=s.id,
        product_id=product.id,
        product_name=product.name,
        quantity=qty,
        unit_price=amount / qty,
        line_total=amount,
    )
    sess.add(si)
    sess.commit()
    sess.refresh(s)
    return s


# ════════════════════════════════════════════════════════════════════════════
# T1 – Dashboard summary loads on empty DB
# ════════════════════════════════════════════════════════════════════════════
print("\nT1 – Summary loads on empty DB")
with db_session() as sess:
    _clear(sess)
try:
    result = call(get_dashboard_summary)
    assert result.total_revenue == 0.0, "revenue should be 0"
    assert result.total_transactions == 0, "txns should be 0"
    assert result.total_products == 0, "products should be 0"
    assert result.today_revenue == 0.0, "today revenue should be 0"
    ok("T1 – summary loads, all zeros on empty DB")
except Exception as e:
    fail("T1", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T2 – Revenue is sum of ALL sales (Sale model has no status column)
# ════════════════════════════════════════════════════════════════════════════
print("\nT2 – Revenue matches all sales")
with db_session() as sess:
    _clear(sess)
    p = _product(sess)
    _sale(sess, p, qty=2, amount=300.0)
    _sale(sess, p, qty=1, amount=150.0)
try:
    result = call(get_dashboard_summary)
    expected = 450.0
    assert result.total_revenue == expected, f"expected {expected}, got {result.total_revenue}"
    ok(f"T2 – revenue = {result.total_revenue}")
except Exception as e:
    fail("T2", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T3 – Transaction count is correct
# ════════════════════════════════════════════════════════════════════════════
print("\nT3 – Transaction count")
try:
    result = call(get_dashboard_summary)
    # 2 sales seeded in T2
    assert result.total_transactions == 2, f"expected 2, got {result.total_transactions}"
    ok(f"T3 – transaction count = {result.total_transactions}")
except Exception as e:
    fail("T3", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T4 – Product count
# ════════════════════════════════════════════════════════════════════════════
print("\nT4 – Product count")
with db_session() as sess:
    _clear(sess)
    _product(sess, name="Apple",  sku="SKU-A")
    _product(sess, name="Banana", sku="SKU-B")
    _product(sess, name="Cherry", sku="SKU-C")
try:
    result = call(get_dashboard_summary)
    assert result.total_products == 3, f"expected 3, got {result.total_products}"
    ok(f"T4 – product count = {result.total_products}")
except Exception as e:
    fail("T4", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T5 – Low-stock count (uses Product.quantity column)
# ════════════════════════════════════════════════════════════════════════════
print("\nT5 – Low-stock count")
with db_session() as sess:
    _clear(sess)
    _product(sess, name="OK",        sku="SKU-OK",  qty=100, threshold=5)
    _product(sess, name="Low",       sku="SKU-LO",  qty=3,   threshold=5)   # low
    _product(sess, name="OutStock",  sku="SKU-OOS", qty=0,   threshold=5)   # out-of-stock
try:
    result = call(get_dashboard_summary)
    assert result.low_stock_count == 1,    f"expected 1 low, got {result.low_stock_count}"
    assert result.out_of_stock_count == 1, f"expected 1 oos, got {result.out_of_stock_count}"
    ok(f"T5 – low={result.low_stock_count}, oos={result.out_of_stock_count}")
except Exception as e:
    fail("T5", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T6 – Sales trend returns exactly 7 entries
# ════════════════════════════════════════════════════════════════════════════
print("\nT6 – Sales trend: 7 entries")
with db_session() as sess:
    _clear(sess)
    p = _product(sess)
    _sale(sess, p, qty=1, amount=100.0, days_ago=0)
    _sale(sess, p, qty=2, amount=200.0, days_ago=3)
try:
    trend = call(get_sales_trend)
    assert len(trend) == 7, f"expected 7, got {len(trend)}"
    # Dates should be in ascending order
    dates = [t.date for t in trend]
    assert dates == sorted(dates), "dates not in order"
    total = sum(t.revenue for t in trend)
    assert total == 300.0, f"total trend revenue should be 300, got {total}"
    ok(f"T6 – 7 entries returned, total revenue {total}")
except Exception as e:
    fail("T6", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T7 – Top products calculated from sale_items
# ════════════════════════════════════════════════════════════════════════════
print("\nT7 – Top products")
with db_session() as sess:
    _clear(sess)
    p1 = _product(sess, name="Rice",   sku="SKU-R1")
    p2 = _product(sess, name="Sugar",  sku="SKU-S2")
    _sale(sess, p1, qty=10, amount=500.0)   # most sold
    _sale(sess, p2, qty=3,  amount=150.0)
try:
    tops = call(get_top_products)
    assert len(tops) >= 1, "expected at least 1 top product"
    assert tops[0].product_name == "Rice", f"expected Rice first, got {tops[0].product_name}"
    assert tops[0].total_qty == 10, f"expected qty=10, got {tops[0].total_qty}"
    ok(f"T7 – top product: {tops[0].product_name} qty={tops[0].total_qty}")
except Exception as e:
    fail("T7", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T8 – Recent sales returns max 10
# ════════════════════════════════════════════════════════════════════════════
print("\nT8 – Recent sales ≤ 10")
with db_session() as sess:
    _clear(sess)
    p = _product(sess)
    for i in range(15):
        _sale(sess, p, qty=1, amount=50.0)
try:
    recent = call(get_recent_sales)
    assert len(recent) <= 10, f"expected ≤10, got {len(recent)}"
    ok(f"T8 – recent sales returned {len(recent)} (≤10)")
except Exception as e:
    fail("T8", str(e))


# ════════════════════════════════════════════════════════════════════════════
# T9 – Empty DB → trend returns 7 zero-entries, no crash
# ════════════════════════════════════════════════════════════════════════════
print("\nT9 – Empty DB: trend has 7 zeros, top products empty, no crash")
with db_session() as sess:
    _clear(sess)
try:
    summary = call(get_dashboard_summary)
    trend   = call(get_sales_trend)
    tops    = call(get_top_products)
    recent  = call(get_recent_sales)
    assert len(trend) == 7, f"expected 7, got {len(trend)}"
    assert all(t.revenue == 0.0 for t in trend), "all revenues should be 0"
    assert len(tops)   == 0
    assert len(recent) == 0
    assert summary.total_revenue == 0.0
    ok("T9 – empty DB handled without errors, 7 zero-trend entries")
except Exception as e:
    fail("T9", str(e))


# ── Summary ───────────────────────────────────────────────────────────────────
print(f"\n{'='*50}")
print(f"Stage 10 Tests: {PASS} passed, {FAIL} failed")
if FAIL:
    sys.exit(1)
