"""
test_final_integration.py
=========================
Comprehensive end-to-end integration tests for VyapaarVoice POS.
Covers all 7 workflows specified in the final testing brief:
  1. Application startup / imports
  2. Dashboard (summary, trend, top-products, recent-sales)
  3. Product management (add, edit, search, SKU uniqueness, stock)
  4. POS billing (checkout, stock deduction, totals)
  5. Inventory (adjustments, low-stock, movements)
  6. Sales history (list, detail, receipt fields)
  7. Data integrity (no negative stock, correct totals, atomic checkout)

Pattern: direct function calls + in-memory SQLite (no TestClient / no network).
"""

import os
import sys
import uuid
from datetime import date, datetime, timedelta

# ── in-memory SQLite BEFORE any app import ─────────────────────────────────
os.environ["DATABASE_URL"] = "sqlite://"
sys.path.insert(0, ".")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

import app.database as _db
_db.engine       = engine
_db.SessionLocal = SessionLocal

from app.models import Base, Product, Sale, SaleItem, StockMovement
Base.metadata.create_all(bind=engine)

# router functions
from app.routers.products  import (
    add_product, list_products, get_product, update_product, delete_product,
    list_categories, search_products,
)
from app.routers.sales     import checkout, list_sales, get_sale
from app.routers.inventory import (
    get_inventory_summary, adjust_stock, list_movements,
)
from app.routers.dashboard import (
    get_dashboard_summary, get_sales_trend, get_top_products, get_recent_sales,
)
from app.schemas import (
    ProductCreate, ProductUpdate, CheckoutRequest, CheckoutItem,
    StockAdjustmentRequest,
)
from fastapi import HTTPException

# ── Helpers ──────────────────────────────────────────────────────────────────
PASS = FAIL = 0

def ok(name):
    global PASS; PASS += 1
    print(f"  ✅  {name}")

def fail(name, reason):
    global FAIL; FAIL += 1
    print(f"  ❌  {name}: {reason}")

def db():
    s = SessionLocal()
    try: yield s
    finally: s.close()

def call(fn, *args, **kwargs):
    gen = db(); sess = next(gen)
    try:    return fn(*args, db=sess, **kwargs)
    finally:
        try: next(gen)
        except StopIteration: pass

def clear_all():
    s = SessionLocal()
    s.query(StockMovement).delete()
    s.query(SaleItem).delete()
    s.query(Sale).delete()
    s.query(Product).delete()
    s.commit(); s.close()

def _uid(): return str(uuid.uuid4())


# ════════════════════════════════════════════════════════════════════════════
# SECTION 1 — Application startup / imports
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 1 — Application startup & imports")
print("═"*60)

try:
    from app.main import app
    schema = app.openapi()
    paths  = sorted(schema["paths"].keys())
    assert len(paths) == 17, f"expected 17 paths, got {len(paths)}"
    ok(f"S1-T1 — FastAPI app imports cleanly, {len(paths)} paths registered")
except Exception as e:
    fail("S1-T1 — App import", str(e))

try:
    required = [
        "/api/health", "/api/health/db",
        "/api/products/", "/api/products/search", "/api/products/categories",
        "/api/products/{product_id}",
        "/api/sales/", "/api/sales/checkout", "/api/sales/summary",
        "/api/sales/{sale_id}",
        "/api/inventory/summary", "/api/inventory/adjustments",
        "/api/inventory/movements",
        "/api/dashboard/summary", "/api/dashboard/sales-trend",
        "/api/dashboard/top-products", "/api/dashboard/recent-sales",
    ]
    for p in required:
        assert p in paths, f"missing path: {p}"
    ok("S1-T2 — All 17 required API paths present")
except Exception as e:
    fail("S1-T2 — Required paths", str(e))

try:
    from app.routers import health, products, sales, inventory, dashboard
    ok("S1-T3 — All 5 routers import without error")
except Exception as e:
    fail("S1-T3 — Router imports", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 2 — Dashboard (empty DB + with data)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 2 — Dashboard")
print("═"*60)
clear_all()

try:
    s = call(get_dashboard_summary)
    assert s.total_revenue       == 0.0
    assert s.total_transactions  == 0
    assert s.total_products      == 0
    assert s.today_revenue       == 0.0
    assert s.low_stock_count     == 0
    assert s.out_of_stock_count  == 0
    ok("S2-T1 — Dashboard summary: empty DB returns all zeros")
except Exception as e:
    fail("S2-T1 — Dashboard summary empty", str(e))

try:
    trend = call(get_sales_trend)
    assert len(trend) == 7, f"expected 7, got {len(trend)}"
    assert all(t.revenue == 0.0 for t in trend)
    ok("S2-T2 — Sales trend: 7 zero-entries on empty DB")
except Exception as e:
    fail("S2-T2 — Sales trend empty", str(e))

try:
    tops   = call(get_top_products)
    recent = call(get_recent_sales)
    assert tops   == []
    assert recent == []
    ok("S2-T3 — Top products & recent sales: empty lists on empty DB")
except Exception as e:
    fail("S2-T3 — Top/recent empty", str(e))

# Seed data and re-verify
sess = SessionLocal()
p1 = Product(name="Basmati Rice", sku="RICE-001", price=120.0, cost_price=90.0, quantity=100, low_stock_threshold=10)
p2 = Product(name="Sugar",        sku="SUGR-001", price=50.0,  cost_price=35.0, quantity=5,   low_stock_threshold=10)
p3 = Product(name="Tea Powder",   sku="TEA-001",  price=200.0, cost_price=140.0,quantity=0,   low_stock_threshold=10)
sess.add_all([p1, p2, p3]); sess.flush()

sale = Sale(total_amount=600.0, subtotal=600.0, discount=0, payment_method="Cash",
            idempotency_key=_uid(), created_at=datetime.now())
sess.add(sale); sess.flush()
sess.add(SaleItem(sale_id=sale.id, product_id=p1.id, product_name=p1.name,
                  quantity=5, unit_price=120.0, line_total=600.0))
sess.commit(); sess.close()

try:
    s = call(get_dashboard_summary)
    assert s.total_revenue      == 600.0,  f"got {s.total_revenue}"
    assert s.total_transactions == 1,       f"got {s.total_transactions}"
    assert s.total_products     == 3,       f"got {s.total_products}"
    assert s.low_stock_count    == 1,       f"got {s.low_stock_count}"   # Sugar qty=5 <= 10
    assert s.out_of_stock_count == 1,       f"got {s.out_of_stock_count}" # Tea qty=0
    ok("S2-T4 — Dashboard summary with data: revenue, counts, alerts correct")
except Exception as e:
    fail("S2-T4 — Dashboard summary with data", str(e))

try:
    trend = call(get_sales_trend)
    assert len(trend) == 7
    assert any(t.revenue > 0 for t in trend), "at least one day should have revenue"
    ok("S2-T5 — Sales trend shows today's revenue in 7-day window")
except Exception as e:
    fail("S2-T5 — Sales trend with data", str(e))

try:
    tops = call(get_top_products)
    assert len(tops) >= 1
    assert tops[0].product_name == "Basmati Rice"
    assert tops[0].total_qty    == 5.0
    ok(f"S2-T6 — Top products: {tops[0].product_name} qty={tops[0].total_qty}")
except Exception as e:
    fail("S2-T6 — Top products with data", str(e))

try:
    recent = call(get_recent_sales)
    assert len(recent) >= 1
    assert recent[0].total_amount == 600.0
    ok("S2-T7 — Recent sales returns latest transaction")
except Exception as e:
    fail("S2-T7 — Recent sales with data", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 3 — Product management
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 3 — Product management")
print("═"*60)
clear_all()

try:
    p = call(add_product, product_in=ProductCreate(
        name="Amul Butter", sku="AMUL-BTR-100",
        price=55.0, cost_price=45.0, quantity=80, low_stock_threshold=15,
        category="Dairy", unit="pcs"
    ))
    assert p.id > 0
    assert p.name == "Amul Butter"
    assert p.sku  == "AMUL-BTR-100"
    assert p.quantity == 80
    ok(f"S3-T1 — Add product: id={p.id}, sku={p.sku}, qty={p.quantity}")
except Exception as e:
    fail("S3-T1 — Add product", str(e))

try:
    p2 = call(add_product, product_in=ProductCreate(
        name="Tata Salt", sku="TATA-SALT-1KG",
        price=22.0, quantity=200, category="Grocery"
    ))
    p3 = call(add_product, product_in=ProductCreate(
        name="Fortune Oil", sku="FRTUNE-OIL-1L",
        price=145.0, quantity=50, category="Grocery"
    ))
    ok(f"S3-T2 — Added 2 more products (IDs: {p2.id}, {p3.id})")
except Exception as e:
    fail("S3-T2 — Add multiple products", str(e))

try:
    prods = call(list_products, search=None, category=None)
    assert len(prods) == 3, f"expected 3, got {len(prods)}"
    ok(f"S3-T3 — List products: {len(prods)} products returned")
except Exception as e:
    fail("S3-T3 — List products", str(e))

try:
    # Use list_products directly — search_products wraps it but its `q` param
    # is a FastAPI Query() object that cannot be passed as a plain string.
    results = call(list_products, search="salt", category=None)
    assert len(results) >= 1
    assert any("Salt" in r.name for r in results)
    ok(f"S3-T4 — Search by name 'salt': found {len(results)} result(s)")
except Exception as e:
    fail("S3-T4 — Search by name", str(e))

try:
    results = call(list_products, search="AMUL-BTR", category=None)
    assert len(results) >= 1
    ok(f"S3-T5 — Search by SKU 'AMUL-BTR': found {len(results)} result(s)")
except Exception as e:
    fail("S3-T5 — Search by SKU", str(e))

try:
    cats = call(list_categories)
    assert "Dairy" in cats
    assert "Grocery" in cats
    ok(f"S3-T6 — Categories: {cats}")
except Exception as e:
    fail("S3-T6 — List categories", str(e))

try:
    # Edit price and threshold
    prod_id = call(list_products, search=None, category=None)[0].id
    updated = call(update_product, product_id=prod_id,
                   product_in=ProductUpdate(price=60.0, low_stock_threshold=20))
    assert updated.price == 60.0
    assert updated.low_stock_threshold == 20
    ok(f"S3-T7 — Edit product price=60, threshold=20 ✓")
except Exception as e:
    fail("S3-T7 — Edit product", str(e))

try:
    # SKU uniqueness: adding duplicate SKU must fail
    raised = False
    try:
        call(add_product, product_in=ProductCreate(
            name="Duplicate SKU Product", sku="TATA-SALT-1KG", price=10.0
        ))
    except HTTPException as he:
        raised = (he.status_code == 409)
    assert raised, "Expected 409 for duplicate SKU"
    ok("S3-T8 — Duplicate SKU rejected with 409")
except Exception as e:
    fail("S3-T8 — SKU uniqueness", str(e))

try:
    # Filter by category
    grocery = call(list_products, search=None, category="Grocery")
    assert len(grocery) == 2, f"expected 2 Grocery products, got {len(grocery)}"
    ok(f"S3-T9 — Category filter 'Grocery': {len(grocery)} products")
except Exception as e:
    fail("S3-T9 — Category filter", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 4 — POS Billing
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 4 — POS Billing")
print("═"*60)

# Get current products
sess = SessionLocal()
prods = sess.query(Product).all()
prod_ids = {p.name: p.id for p in prods}
rice_qty_before = next(p.quantity for p in prods if "Butter" in p.name)
sess.close()

try:
    result = call(checkout, payload=CheckoutRequest(
        items=[CheckoutItem(product_id=prod_ids["Amul Butter"], quantity=3)],
        payment_method="Cash",
        discount=0.0,
        idempotency_key=_uid()
    ))
    assert result.id > 0
    assert result.total_amount > 0
    # Access items count inside a fresh session to avoid detached-instance error
    sess = SessionLocal()
    sale_obj = sess.query(Sale).get(result.id)
    item_count = len(sale_obj.items)
    sess.close()
    assert item_count == 1
    ok(f"S4-T1 — Checkout Cash: sale#{result.id}, total=₹{result.total_amount}")
except Exception as e:
    fail("S4-T1 — Checkout Cash", str(e))

try:
    # Verify stock deducted
    sess = SessionLocal()
    p = sess.query(Product).filter_by(name="Amul Butter").first()
    new_qty = p.quantity; sess.close()
    expected = rice_qty_before - 3
    assert new_qty == expected, f"expected {expected}, got {new_qty}"
    ok(f"S4-T2 — Stock deducted: {rice_qty_before} → {new_qty} (-3)")
except Exception as e:
    fail("S4-T2 — Stock deduction", str(e))

try:
    # UPI with discount
    result = call(checkout, payload=CheckoutRequest(
        items=[
            CheckoutItem(product_id=prod_ids["Tata Salt"],   quantity=5),
            CheckoutItem(product_id=prod_ids["Fortune Oil"], quantity=2),
        ],
        payment_method="UPI",
        discount=10.0,
        idempotency_key=_uid()
    ))
    # subtotal = 5*22 + 2*145 = 110+290 = 400; total = 400-10 = 390
    assert result.total_amount == 390.0, f"expected 390, got {result.total_amount}"
    assert result.payment_method == "UPI"
    # Access items count inside a fresh session to avoid detached-instance error
    sess = SessionLocal()
    sale_obj = sess.query(Sale).get(result.id)
    item_count = len(sale_obj.items)
    sess.close()
    assert item_count == 2
    ok(f"S4-T3 — Checkout UPI multi-item with ₹10 discount: total=₹{result.total_amount}")
except Exception as e:
    fail("S4-T3 — Checkout UPI multi-item", str(e))

try:
    # Card payment
    result = call(checkout, payload=CheckoutRequest(
        items=[CheckoutItem(product_id=prod_ids["Fortune Oil"], quantity=1)],
        payment_method="Card",
        discount=0.0,
        idempotency_key=_uid()
    ))
    assert result.payment_method == "Card"
    ok(f"S4-T4 — Checkout Card: total=₹{result.total_amount}")
except Exception as e:
    fail("S4-T4 — Checkout Card", str(e))

try:
    # Idempotency: same key must return existing sale, not duplicate
    key = _uid()
    r1 = call(checkout, payload=CheckoutRequest(
        items=[CheckoutItem(product_id=prod_ids["Tata Salt"], quantity=1)],
        payment_method="Cash", discount=0.0, idempotency_key=key
    ))
    r2 = call(checkout, payload=CheckoutRequest(
        items=[CheckoutItem(product_id=prod_ids["Tata Salt"], quantity=1)],
        payment_method="Cash", discount=0.0, idempotency_key=key
    ))
    assert r1.id == r2.id, f"duplicate should return same sale: {r1.id} vs {r2.id}"
    ok(f"S4-T5 — Idempotency: duplicate key returns same sale#{r1.id}")
except Exception as e:
    fail("S4-T5 — Idempotency", str(e))

try:
    # Backend rejects insufficient stock
    sess = SessionLocal()
    p = sess.query(Product).filter_by(name="Tata Salt").first()
    current_stock = p.quantity; sess.close()
    raised = False
    try:
        call(checkout, payload=CheckoutRequest(
            items=[CheckoutItem(product_id=prod_ids["Tata Salt"],
                                quantity=current_stock + 999)],
            payment_method="Cash", discount=0.0, idempotency_key=_uid()
        ))
    except HTTPException as he:
        raised = he.status_code in (400, 409, 422)
    assert raised, "Expected HTTP error for over-stock"
    ok("S4-T6 — Checkout rejected when quantity > stock")
except Exception as e:
    fail("S4-T6 — Over-stock rejection", str(e))

try:
    # Backend totals — frontend price must NOT be trusted (backend fetches its own)
    # We just verify total_amount = sum of (product.price * qty) - discount
    sess = SessionLocal()
    oil_price = sess.query(Product).filter_by(name="Fortune Oil").first().price
    sess.close()
    result = call(checkout, payload=CheckoutRequest(
        items=[CheckoutItem(product_id=prod_ids["Fortune Oil"], quantity=2)],
        payment_method="Cash", discount=5.0, idempotency_key=_uid()
    ))
    expected_total = round(oil_price * 2 - 5.0, 2)
    assert result.total_amount == expected_total, \
        f"expected {expected_total}, got {result.total_amount}"
    ok(f"S4-T7 — Backend price calculation correct: ₹{result.total_amount}")
except Exception as e:
    fail("S4-T7 — Backend price calculation", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 5 — Inventory management
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 5 — Inventory management")
print("═"*60)

sess = SessionLocal()
p_oil = sess.query(Product).filter_by(name="Fortune Oil").first()
oil_id = p_oil.id; oil_qty = p_oil.quantity; sess.close()

try:
    result = call(adjust_stock, payload=StockAdjustmentRequest(
        product_id=oil_id, adjustment_type="add", quantity=20, reason="Restock"
    ))
    # adjust_stock returns a StockMovement ORM object — query product for new qty
    sess = SessionLocal()
    p_after = sess.query(Product).get(oil_id)
    new_qty = p_after.quantity
    sess.close()
    assert new_qty == oil_qty + 20, f"expected {oil_qty + 20}, got {new_qty}"
    ok(f"S5-T1 — Add stock: {oil_qty} → {new_qty} (+20)")
    oil_qty = new_qty
except Exception as e:
    fail("S5-T1 — Add stock", str(e))

try:
    result = call(adjust_stock, payload=StockAdjustmentRequest(
        product_id=oil_id, adjustment_type="reduce", quantity=5, reason="Damage"
    ))
    # adjust_stock returns a StockMovement ORM object — query product for new qty
    sess = SessionLocal()
    p_after = sess.query(Product).get(oil_id)
    new_qty = p_after.quantity
    sess.close()
    assert new_qty == oil_qty - 5, f"expected {oil_qty - 5}, got {new_qty}"
    ok(f"S5-T2 — Reduce stock: {oil_qty} → {new_qty} (-5)")
    oil_qty = new_qty
except Exception as e:
    fail("S5-T2 — Reduce stock", str(e))

try:
    raised = False
    try:
        call(adjust_stock, payload=StockAdjustmentRequest(
            product_id=oil_id, adjustment_type="reduce",
            quantity=oil_qty + 999, reason="Impossible"
        ))
    except HTTPException as he:
        raised = (he.status_code == 409)
    assert raised, "Expected 409 for negative-stock reduction"
    ok("S5-T3 — Negative-stock reduction rejected with 409")
except Exception as e:
    fail("S5-T3 — Negative stock guard", str(e))

try:
    summary = call(get_inventory_summary)
    # InventorySummary fields: total_products, total_stock_units, low_stock_count,
    # out_of_stock, total_stock_value
    assert summary.total_products >= 3
    assert summary.total_stock_units >= 0
    assert summary.low_stock_count >= 0
    assert summary.out_of_stock >= 0
    assert summary.total_stock_value >= 0
    ok(f"S5-T4 — Inventory summary: {summary.total_products} products, "
       f"{summary.low_stock_count} low-stock, {summary.out_of_stock} OOS "
       f"(total value ₹{summary.total_stock_value})")
except Exception as e:
    fail("S5-T4 — Inventory summary", str(e))

try:
    movements = call(list_movements, product_id=oil_id, limit=50, offset=0)
    types = [m.movement_type for m in movements]
    assert "adjustment_in"  in types, "missing adjustment_in"
    assert "adjustment_out" in types, "missing adjustment_out"
    ok(f"S5-T5 — Stock movements: {len(movements)} records, types={set(types)}")
except Exception as e:
    fail("S5-T5 — Stock movements", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 6 — Sales history
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 6 — Sales history")
print("═"*60)

try:
    all_sales = call(list_sales, search=None, date_from=None, date_to=None,
                     payment_method=None, limit=100, offset=0)
    assert len(all_sales) >= 3, f"expected ≥3 sales, got {len(all_sales)}"
    ok(f"S6-T1 — List sales: {len(all_sales)} transactions returned")
except Exception as e:
    fail("S6-T1 — List sales", str(e))

try:
    cash_sales = call(list_sales, search=None, date_from=None, date_to=None,
                      payment_method="Cash", limit=100, offset=0)
    assert all(s.payment_method == "Cash" for s in cash_sales)
    ok(f"S6-T2 — Filter by Cash: {len(cash_sales)} Cash sales")
except Exception as e:
    fail("S6-T2 — Filter by payment method", str(e))

try:
    today = date.today().isoformat()
    today_sales = call(list_sales, search=None, date_from=today, date_to=today,
                       payment_method=None, limit=100, offset=0)
    assert len(today_sales) >= 1
    ok(f"S6-T3 — Filter by today's date: {len(today_sales)} sales")
except Exception as e:
    fail("S6-T3 — Filter by date", str(e))

try:
    # Search by sale ID
    first_id = call(list_sales, search=None, date_from=None, date_to=None,
                    payment_method=None, limit=100, offset=0)[0].id
    found = call(list_sales, search=str(first_id), date_from=None, date_to=None,
                 payment_method=None, limit=100, offset=0)
    assert any(s.id == first_id for s in found)
    ok(f"S6-T4 — Search by transaction ID #{first_id}: found")
except Exception as e:
    fail("S6-T4 — Search by transaction ID", str(e))

try:
    # Transaction detail — access lazy items inside a fresh session
    sess = SessionLocal()
    sale = sess.query(Sale).first()
    sale_id = sale.id
    item_count = len(sale.items)
    has_fields = all(hasattr(sale, f) for f in ["id", "total_amount", "payment_method", "created_at"])
    sess.close()
    assert has_fields
    assert item_count >= 1
    ok(f"S6-T5 — Transaction detail: sale#{sale_id}, {item_count} line item(s)")
except Exception as e:
    fail("S6-T5 — Transaction detail", str(e))

try:
    # Receipt fields — verify sale + first item have all required fields
    sess = SessionLocal()
    sale = sess.query(Sale).first()
    sale_id = sale.id
    required_sale_fields = ["id", "total_amount", "payment_method", "created_at", "items"]
    for f in required_sale_fields:
        assert hasattr(sale, f), f"missing field: {f}"
    item = sale.items[0]
    item_fields = ["product_name", "quantity", "unit_price", "line_total"]
    for f in item_fields:
        assert hasattr(item, f), f"missing item field: {f}"
    n_items = len(sale.items)
    sess.close()
    ok(f"S6-T6 — Receipt fields complete: sale + {n_items} line item(s)")
except Exception as e:
    fail("S6-T6 — Receipt field completeness", str(e))

try:
    # Pagination
    page1 = call(list_sales, search=None, date_from=None, date_to=None,
                 payment_method=None, limit=2, offset=0)
    page2 = call(list_sales, search=None, date_from=None, date_to=None,
                 payment_method=None, limit=2, offset=2)
    ids1 = {s.id for s in page1}
    ids2 = {s.id for s in page2}
    assert ids1.isdisjoint(ids2) or len(page2) == 0, "pagination overlap"
    ok(f"S6-T7 — Pagination: page1={len(page1)}, page2={len(page2)} (no overlap)")
except Exception as e:
    fail("S6-T7 — Pagination", str(e))


# ════════════════════════════════════════════════════════════════════════════
# SECTION 7 — Data integrity
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
print("SECTION 7 — Data integrity")
print("═"*60)

try:
    # Stock never negative
    sess = SessionLocal()
    prods = sess.query(Product).all()
    negatives = [p.name for p in prods if p.quantity < 0]
    sess.close()
    assert negatives == [], f"negative stock found: {negatives}"
    ok("S7-T1 — All products have non-negative stock ✓")
except Exception as e:
    fail("S7-T1 — Non-negative stock", str(e))

try:
    # Totals calculated correctly on backend
    sess = SessionLocal()
    sales_list = sess.query(Sale).all()
    errors = []
    for s in sales_list:
        items = sess.query(SaleItem).filter_by(sale_id=s.id).all()
        expected_subtotal = sum(i.line_total for i in items)
        expected_total    = max(expected_subtotal - (s.discount or 0), 0)
        if abs(s.total_amount - expected_total) > 0.02:
            errors.append(f"sale#{s.id}: stored={s.total_amount}, calc={expected_total:.2f}")
    sess.close()
    assert errors == [], f"total mismatches: {errors}"
    ok(f"S7-T2 — Totals correct for all {len(sales_list)} sales")
except Exception as e:
    fail("S7-T2 — Total calculations", str(e))

try:
    # Stock movements match every sale
    sess = SessionLocal()
    sales_list = sess.query(Sale).all()
    errors = []
    for s in sales_list:
        items = sess.query(SaleItem).filter_by(sale_id=s.id).all()
        for item in items:
            mv = sess.query(StockMovement).filter_by(
                sale_id=s.id, product_id=item.product_id
            ).first()
            if mv is None:
                errors.append(f"sale#{s.id} prod#{item.product_id}: no movement")
    sess.close()
    assert errors == [], f"missing movements: {errors}"
    ok("S7-T3 — Every sale has matching stock movement records ✓")
except Exception as e:
    fail("S7-T3 — Sale-movement integrity", str(e))

try:
    # Atomic checkout: a bad item in a multi-item order must rollback everything
    sess = SessionLocal()
    good_prod = sess.query(Product).filter(Product.quantity > 0).first()
    good_id  = good_prod.id; good_qty_before = good_prod.quantity
    total_sales_before = sess.query(Sale).count()
    sess.close()

    raised = False
    try:
        call(checkout, payload=CheckoutRequest(
            items=[
                CheckoutItem(product_id=good_id, quantity=1),
                CheckoutItem(product_id=999999,  quantity=1),  # non-existent product
            ],
            payment_method="Cash", discount=0.0, idempotency_key=_uid()
        ))
    except HTTPException:
        raised = True

    sess = SessionLocal()
    good_prod_after  = sess.query(Product).get(good_id)
    total_sales_after = sess.query(Sale).count()
    sess.close()

    assert raised, "Expected HTTPException for invalid product"
    assert good_prod_after.quantity == good_qty_before, \
        f"Stock changed despite failed checkout: {good_qty_before}→{good_prod_after.quantity}"
    assert total_sales_after == total_sales_before, \
        "New sale was partially created despite error"
    ok("S7-T4 — Atomic rollback: failed checkout leaves stock and sales unchanged ✓")
except Exception as e:
    fail("S7-T4 — Atomic rollback", str(e))

try:
    # Existing records not deleted: count must be consistent
    sess = SessionLocal()
    prod_count = sess.query(Product).count()
    sale_count = sess.query(Sale).count()
    item_count = sess.query(SaleItem).count()
    mv_count   = sess.query(StockMovement).count()
    sess.close()
    assert prod_count >= 3,  f"products: {prod_count}"
    assert sale_count >= 3,  f"sales: {sale_count}"
    assert item_count >= 3,  f"sale_items: {item_count}"
    assert mv_count   >= 2,  f"stock_movements: {mv_count}"
    ok(f"S7-T5 — Records intact: {prod_count} products, {sale_count} sales, "
       f"{item_count} items, {mv_count} movements ✓")
except Exception as e:
    fail("S7-T5 — Record integrity", str(e))


# ════════════════════════════════════════════════════════════════════════════
# FINAL SUMMARY
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "═"*60)
total = PASS + FAIL
print(f"FINAL INTEGRATION RESULTS: {PASS}/{total} passed, {FAIL} failed")
print("═"*60)
if FAIL:
    sys.exit(1)
