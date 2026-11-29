"""
test_step9.py — Stage 9: Sales History & Transaction Management Tests
=====================================================================
Tests (direct function calls, in-memory SQLite):
  T1  - Display completed sales (list endpoint returns real data)
  T2  - Search by transaction ID
  T3  - Filter by date range
  T4  - Filter by payment method
  T5  - Open transaction detail (items, prices, subtotal, discount, total)
  T6  - Verify total revenue matches DB records (summary endpoint)
  T7  - Verify previous transactions remain unchanged after new sale
  T8  - Verify receipt data completeness (all fields for printing)
  T9  - Void sale restores stock correctly

Run from backend/ directory:
  .venv\Scripts\python.exe test_step9.py
"""
import os, sys, uuid
sys.path.insert(0, '.')

os.environ["DATABASE_URL"] = "sqlite://"

from sqlalchemy import create_engine, event as sa_event
from sqlalchemy.orm import sessionmaker, Session

TEST_ENGINE = create_engine("sqlite://", connect_args={"check_same_thread": False})

@sa_event.listens_for(TEST_ENGINE, "connect")
def _fk(conn, _):
    conn.execute("PRAGMA foreign_keys=ON")

import app.database as _db
_db.engine        = TEST_ENGINE
_db.SessionLocal  = sessionmaker(autocommit=False, autoflush=False, bind=TEST_ENGINE)

from app.models import Base, Product, Sale, SaleItem, StockMovement
Base.metadata.create_all(bind=TEST_ENGINE)

from app.schemas import (
    ProductCreate, CheckoutRequest, CheckoutItem,
)
from app.routers.products  import add_product
from app.routers.sales     import checkout, list_sales, get_sale, get_sales_summary, void_sale

PASS = []
FAIL = []

def ok(name, detail=""):
    PASS.append(name)
    print(f"  PASS {name}" + (f" - {detail}" if detail else ""))

def fail(name, detail=""):
    FAIL.append(name)
    print(f"  FAIL {name}" + (f" - {detail}" if detail else ""))

def section(title):
    print(f"\n{'='*60}\n  {title}\n{'='*60}")

def db():
    return Session(TEST_ENGINE)

state = {}

# ── Setup: create 3 products ───────────────────────────────────────────────────
section("SETUP - Create test products")
try:
    uniq = uuid.uuid4().hex[:6]
    products_data = [
        ProductCreate(name=f"Rice {uniq}",  sku=f"RICE-{uniq}",  price=50.0,  quantity=100, low_stock_threshold=10),
        ProductCreate(name=f"Sugar {uniq}", sku=f"SUGR-{uniq}",  price=40.0,  quantity=80,  low_stock_threshold=10),
        ProductCreate(name=f"Oil {uniq}",   sku=f"OIL-{uniq}",   price=120.0, quantity=50,  low_stock_threshold=5),
    ]
    state["products"] = []
    with db() as sess:
        for pd in products_data:
            p = add_product(pd, sess)
            state["products"].append({"id": p.id, "name": p.name, "price": p.price, "qty": p.quantity})
    print(f"  Created {len(state['products'])} test products: {[p['name'] for p in state['products']]}")
except Exception as e:
    print(f"  SETUP FAILED: {e}")
    sys.exit(1)


# ── Setup: create 3 sales ──────────────────────────────────────────────────────
section("SETUP - Create test sales")
try:
    pids = state["products"]
    sales_data = [
        # Sale A — Cash, 2 products, with discount
        CheckoutRequest(
            items=[CheckoutItem(product_id=pids[0]["id"], quantity=2),
                   CheckoutItem(product_id=pids[1]["id"], quantity=3)],
            discount=10.0, payment_method="Cash",
            customer_name="Test Customer A",
            idempotency_key=f"test-s9-A-{uniq}",
        ),
        # Sale B — UPI, 1 product, no discount
        CheckoutRequest(
            items=[CheckoutItem(product_id=pids[1]["id"], quantity=1)],
            discount=0.0, payment_method="UPI",
            customer_name="Test Customer B",
            idempotency_key=f"test-s9-B-{uniq}",
        ),
        # Sale C — Card, 1 product
        CheckoutRequest(
            items=[CheckoutItem(product_id=pids[2]["id"], quantity=2)],
            discount=0.0, payment_method="Card",
            customer_name="Test Customer C",
            idempotency_key=f"test-s9-C-{uniq}",
        ),
    ]
    state["sales"] = []
    for req in sales_data:
        with db() as sess:
            s = checkout(req, sess)
            state["sales"].append(s.id)
    print(f"  Created 3 test sales: {state['sales']}")
except Exception as e:
    print(f"  SETUP FAILED: {e}")
    import traceback; traceback.print_exc()
    sys.exit(1)


# ── T1: Display completed sales ────────────────────────────────────────────────
section("T1 - Display completed sales")
try:
    with db() as sess:
        sales = list_sales(
            search=None, date_from=None, date_to=None,
            payment_method=None, limit=100, offset=0, db=sess
        )
    our_ids = set(state["sales"])
    found = [s for s in sales if s.id in our_ids]
    if len(found) == 3:
        ok("T1", f"All 3 test sales returned. Total in list: {len(sales)}")
        # Verify fields
        for s in found:
            assert s.total_amount > 0, "total_amount must be > 0"
            assert s.item_count > 0,   "item_count must be > 0"
            assert s.created_at is not None, "created_at missing"
        ok("T1b", "Fields: total_amount, item_count, payment_method, created_at all present")
    else:
        fail("T1", f"Expected 3 test sales, found {len(found)}")
except Exception as e:
    fail("T1", str(e))


# ── T2: Search by transaction ID ───────────────────────────────────────────────
section("T2 - Search by transaction ID")
try:
    target_id = state["sales"][0]
    with db() as sess:
        results = list_sales(
            search=str(target_id), date_from=None, date_to=None,
            payment_method=None, limit=100, offset=0, db=sess
        )
    hit = [s for s in results if s.id == target_id]
    if hit:
        ok("T2", f"Found sale #{target_id} by ID search")
    else:
        fail("T2", f"Sale #{target_id} not found by ID search, got {[s.id for s in results]}")
except Exception as e:
    fail("T2", str(e))


# ── T3: Filter by date range ───────────────────────────────────────────────────
section("T3 - Filter by date range")
try:
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date().strftime("%Y-%m-%d")

    # today range should return all 3 test sales
    with db() as sess:
        results = list_sales(
            search=None, date_from=today, date_to=today,
            payment_method=None, limit=100, offset=0, db=sess
        )
    our_ids = set(state["sales"])
    found_today = [s for s in results if s.id in our_ids]
    if len(found_today) == 3:
        ok("T3", f"Date filter: all 3 sales found for today ({today})")
    else:
        fail("T3", f"Expected 3, found {len(found_today)} for date={today}")

    # Future date range should return 0 of our test sales
    with db() as sess:
        results_future = list_sales(
            search=None, date_from="2030-01-01", date_to="2030-12-31",
            payment_method=None, limit=100, offset=0, db=sess
        )
    our_future = [s for s in results_future if s.id in our_ids]
    if len(our_future) == 0:
        ok("T3b", "Date filter: 0 sales for future date range (correct)")
    else:
        fail("T3b", f"Expected 0 for future range, got {len(our_future)}")
except Exception as e:
    fail("T3", str(e))


# ── T4: Filter by payment method ───────────────────────────────────────────────
section("T4 - Filter by payment method")
try:
    for method, expected_count in [("Cash", 1), ("UPI", 1), ("Card", 1)]:
        with db() as sess:
            results = list_sales(
                search=None, date_from=None, date_to=None,
                payment_method=method, limit=100, offset=0, db=sess
            )
        our_ids = set(state["sales"])
        found = [s for s in results if s.id in our_ids]
        if len(found) == expected_count:
            ok(f"T4-{method}", f"{method} filter: {len(found)} sale(s) found")
        else:
            fail(f"T4-{method}", f"{method}: expected {expected_count} got {len(found)}")
except Exception as e:
    fail("T4", str(e))


# ── T5: Transaction detail (items, prices, subtotal, discount, total) ──────────
section("T5 - Open transaction detail")
try:
    # Sale A: 2×Rice(₹50) + 3×Sugar(₹40) = 100+120 = 220 subtotal, −10 discount = 210 total
    sale_a_id = state["sales"][0]
    with db() as sess:
        d = get_sale(sale_a_id, sess)
        # Access items INSIDE session before it closes
        n_items    = len(d.items)
        subtotal   = d.subtotal
        discount   = d.discount
        total      = d.total_amount
        line_checks = [(it.unit_price, it.quantity, it.line_total) for it in d.items]

    assert n_items == 2, f"Expected 2 items, got {n_items}"
    assert subtotal == 220.0, f"Expected subtotal=220, got {subtotal}"
    assert discount == 10.0,  f"Expected discount=10, got {discount}"
    assert total == 210.0, f"Expected total=210, got {total}"

    for price, qty, line_total in line_checks:
        expected_line = round(price * qty, 2)
        assert round(line_total, 2) == expected_line, \
            f"Line total mismatch: {line_total} != {expected_line}"

    ok("T5",  f"Sale #{sale_a_id}: subtotal=₹{subtotal} discount=₹{discount} total=₹{total}")
    ok("T5b", f"Line totals correct for {n_items} items")
except Exception as e:
    fail("T5", str(e))


# ── T6: Verify total revenue matches DB records ────────────────────────────────
section("T6 - Verify total revenue via summary endpoint")
try:
    with db() as sess:
        summary = get_sales_summary(sess)

    # Manually calculate expected from DB
    with db() as sess:
        all_sales = sess.query(Sale).all()
    db_total = round(sum(s.total_amount for s in all_sales), 2)
    api_total = round(summary.total_revenue, 2)

    if abs(db_total - api_total) < 0.01:
        ok("T6", f"Revenue matches: API={api_total} DB={db_total}")
    else:
        fail("T6", f"Mismatch: API={api_total} DB={db_total}")

    # Verify today's count >= 3
    if summary.today_sales_count >= 3:
        ok("T6b", f"today_sales_count={summary.today_sales_count} (>= 3 test sales)")
    else:
        fail("T6b", f"today_sales_count={summary.today_sales_count} expected >= 3")

    # Verify avg_transaction
    if summary.avg_transaction > 0:
        ok("T6c", f"avg_transaction=₹{summary.avg_transaction}")
    else:
        fail("T6c", f"avg_transaction={summary.avg_transaction} should be > 0")
except Exception as e:
    fail("T6", str(e))


# ── T7: Previous transactions unchanged after new sale ─────────────────────────
section("T7 - Previous transactions remain unchanged")
try:
    sale_a_id = state["sales"][0]
    with db() as sess:
        d_before = get_sale(sale_a_id, sess)
        total_before = d_before.total_amount
        items_before = len(d_before.items)

    # Create a 4th sale
    with db() as sess:
        new_sale = checkout(CheckoutRequest(
            items=[CheckoutItem(product_id=state["products"][0]["id"], quantity=1)],
            discount=0, payment_method="Cash",
            idempotency_key=f"test-s9-D-{uniq}",
        ), sess)
        state["sale_d"] = new_sale.id

    # Re-read Sale A — should be identical
    with db() as sess:
        d_after = get_sale(sale_a_id, sess)
        total_after = d_after.total_amount
        items_after = len(d_after.items)

    if total_before == total_after and items_before == items_after:
        ok("T7", f"Sale #{sale_a_id} unchanged: total=₹{total_after} items={items_after}")
    else:
        fail("T7", f"Sale changed! before={total_before}/{items_before} after={total_after}/{items_after}")
except Exception as e:
    fail("T7", str(e))


# ── T8: Receipt data completeness ─────────────────────────────────────────────
section("T8 - Verify receipt data completeness (print-ready)")
try:
    sale_a_id = state["sales"][0]
    with db() as sess:
        d = get_sale(sale_a_id, sess)
        # Gather inside session
        receipt_data = {
            "id": d.id,
            "customer_name": d.customer_name,
            "subtotal": d.subtotal,
            "discount": d.discount,
            "total_amount": d.total_amount,
            "payment_method": d.payment_method,
            "created_at": d.created_at,
            "items": [
                {
                    "id": it.id,
                    "product_name": it.product_name,
                    "quantity": it.quantity,
                    "unit_price": it.unit_price,
                    "line_total": it.line_total,
                }
                for it in d.items
            ],
        }

    required_top  = ["id","customer_name","subtotal","discount","total_amount","payment_method","created_at","items"]
    required_item = ["id","product_name","quantity","unit_price","line_total"]

    missing_top  = [f for f in required_top  if receipt_data.get(f) is None and f not in ("customer_name",)]
    missing_item = []
    if receipt_data["items"]:
        missing_item = [f for f in required_item if receipt_data["items"][0].get(f) is None]

    if not missing_top and not missing_item:
        ok("T8", f"All receipt fields present — {len(receipt_data['items'])} line item(s)")
    else:
        fail("T8", f"Missing top: {missing_top}  Missing item: {missing_item}")
except Exception as e:
    fail("T8", str(e))


# ── T9: Void sale restores stock ───────────────────────────────────────────────
section("T9 - Void sale restores stock")
try:
    # Get qty before void for Sale B (1×Sugar)
    sugar_id = state["products"][1]["id"]
    with db() as sess:
        sugar_before = sess.query(Product).filter(Product.id == sugar_id).first().quantity
    sale_b_id = state["sales"][1]  # UPI, 1×Sugar

    with db() as sess:
        result = void_sale(sale_b_id, sess)

    with db() as sess:
        sugar_after = sess.query(Product).filter(Product.id == sugar_id).first().quantity

    if sugar_after == sugar_before + 1:
        ok("T9", f"Stock restored: Sugar qty {sugar_before} → {sugar_after} after voiding sale #{sale_b_id}")
    else:
        fail("T9", f"Expected {sugar_before+1} got {sugar_after}")

    # Verify sale no longer exists
    with db() as sess:
        try:
            get_sale(sale_b_id, sess)
            fail("T9b", "Sale still exists after void!")
        except Exception as ex:
            if "404" in str(ex) or "not found" in str(ex).lower():
                ok("T9b", f"Sale #{sale_b_id} correctly removed from DB")
            else:
                raise
except Exception as e:
    import traceback; traceback.print_exc()
    fail("T9", str(e))


# ── Results ────────────────────────────────────────────────────────────────────
section("RESULTS")
total = len(PASS) + len(FAIL)
print(f"\n  Passed: {len(PASS)}/{total}")
if FAIL:
    print(f"  Failed: {FAIL}")
else:
    print("  All tests passed!")

sys.exit(0 if not FAIL else 1)
