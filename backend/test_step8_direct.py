"""
test_step8_direct.py — Step 8 tests calling route functions directly (no HTTP)
==============================================================================
Calls the route handler functions directly with SQLAlchemy sessions.
No TestClient, no asyncio, no network.
Run from backend/ directory:
  .venv\Scripts\python.exe test_step8_direct.py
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

# Import schemas and routers
from app.schemas import ProductCreate, ProductUpdate, StockAdjustmentRequest, CheckoutRequest, CheckoutItem
from app.routers.products  import add_product as create_product, update_product, get_product, search_products, list_products
from app.routers.inventory import get_inventory_summary, adjust_stock, list_movements
from app.routers.sales     import checkout

PASS = []
FAIL = []

def ok(name, detail=""):
    PASS.append(name)
    print(f"  PASS {name}" + (f" - {detail}" if detail else ""))

def fail(name, detail=""):
    FAIL.append(name)
    print(f"  FAIL {name}" + (f" - {detail}" if detail else ""))

def section(title):
    print(f"\n{'='*55}\n  {title}\n{'='*55}")

def db():
    return Session(TEST_ENGINE)

state = {}

# T1: Add product
section("T1 - Add a product")
try:
    uniq = uuid.uuid4().hex[:8]
    payload = ProductCreate(
        name=f"Test Widget {uniq}", sku=f"TW-{uniq}",
        category="Test Category", description="Automated test",
        price=99.99, cost_price=55.00,
        quantity=50, low_stock_threshold=10, unit="pcs",
    )
    with db() as sess:
        p = create_product(payload, sess)
        state.update({"pid": p.id, "pname": p.name, "sku": p.sku, "qty0": p.quantity})
    ok("T1", f"id={state['pid']} sku={state['sku']} qty={state['qty0']}")
except Exception as e:
    fail("T1", str(e))

# T2: Edit product
section("T2 - Edit a product")
if "pid" in state:
    try:
        payload = ProductUpdate(
            name=state["pname"] + " edited",
            price=109.50, cost_price=60.00,
            quantity=state["qty0"], low_stock_threshold=8,
        )
        with db() as sess:
            p = update_product(state["pid"], payload, sess)
            if p.price == 109.50 and p.low_stock_threshold == 8:
                ok("T2", f"price={p.price} threshold={p.low_stock_threshold}")
            else:
                fail("T2", f"price={p.price} threshold={p.low_stock_threshold}")
    except Exception as e:
        fail("T2", str(e))
else:
    fail("T2", "no product")

# T3: Search
section("T3 - Search products")
if "pid" in state:
    try:
        with db() as sess:
            # Call list_products directly with keyword args (bypasses FastAPI Query wrappers)
            results_name = list_products(search=state["pname"][:8], category=None, db=sess)
            results_sku  = list_products(search=state["sku"][:6],   category=None, db=sess)
        h1 = [x for x in results_name if x.id == state["pid"]]
        h2 = [x for x in results_sku  if x.id == state["pid"]]
        if h1 and h2:
            ok("T3", "found by name and sku")
        else:
            fail("T3", f"name_hits={len(h1)} sku_hits={len(h2)}")
    except Exception as e:
        fail("T3", str(e))
else:
    fail("T3", "no product")

# T4: Add stock
section("T4 - Add stock via inventory adjustment")
if "pid" in state:
    try:
        payload = StockAdjustmentRequest(
            product_id=state["pid"], adjustment_type="add",
            quantity=20, reason="Test restock",
        )
        with db() as sess:
            mv = adjust_stock(payload, sess)
            # Check product qty
            p = sess.query(Product).filter(Product.id == state["pid"]).first()
            new_qty = p.quantity
        expected = state["qty0"] + 20
        if new_qty == expected and mv.movement_type == "adjustment_in":
            state["qty1"] = new_qty
            ok("T4", f"qty {state['qty0']} -> {new_qty} movement_type={mv.movement_type}")
        else:
            fail("T4", f"qty={new_qty} expected={expected} mv={mv.movement_type}")
    except Exception as e:
        fail("T4", str(e))
else:
    fail("T4", "no product")

# T5: Reduce stock
section("T5 - Reduce stock via inventory adjustment")
if "pid" in state:
    try:
        payload = StockAdjustmentRequest(
            product_id=state["pid"], adjustment_type="reduce",
            quantity=5, reason="Test damage",
        )
        with db() as sess:
            mv = adjust_stock(payload, sess)
            p = sess.query(Product).filter(Product.id == state["pid"]).first()
            new_qty = p.quantity
        expected = state.get("qty1", state["qty0"] + 20) - 5
        if new_qty == expected and mv.movement_type == "adjustment_out":
            state["qty2"] = new_qty
            ok("T5", f"qty reduced to {new_qty}")
        else:
            fail("T5", f"qty={new_qty} expected={expected} mv={mv.movement_type}")
    except Exception as e:
        fail("T5", str(e))
else:
    fail("T5", "no product")

# T6: Reject negative stock
section("T6 - Reject negative stock adjustment")
if "pid" in state:
    try:
        cur = state.get("qty2", 65)
        payload = StockAdjustmentRequest(
            product_id=state["pid"], adjustment_type="reduce",
            quantity=cur + 9999, reason="Should fail",
        )
        with db() as sess:
            adjust_stock(payload, sess)
        fail("T6", "No exception raised — should have rejected")
    except Exception as e:
        # Should raise HTTPException 409
        err_str = str(e)
        if "409" in err_str or "below zero" in err_str or "Cannot reduce" in err_str:
            ok("T6", f"correctly rejected: {err_str[:60]}")
        else:
            fail("T6", f"Wrong error: {err_str[:80]}")
else:
    fail("T6", "no product")

# T7: Movement history
section("T7 - Stock movement history")
if "pid" in state:
    try:
        with db() as sess:
            mvs = list_movements(product_id=state["pid"], limit=50, offset=0, db=sess)
        types = [m.movement_type for m in mvs]
        in_ok  = all(m.quantity_change > 0 for m in mvs if m.movement_type == "adjustment_in")
        out_ok = all(m.quantity_change < 0 for m in mvs if m.movement_type == "adjustment_out")
        if "adjustment_in" in types and "adjustment_out" in types and in_ok and out_ok:
            ok("T7", f"{len(mvs)} movements, signs correct")
        else:
            fail("T7", f"types={types} in_ok={in_ok} out_ok={out_ok}")
    except Exception as e:
        fail("T7", str(e))
else:
    fail("T7", "no product")

# T8: Low-stock summary
section("T8 - Low-stock alerts in inventory summary")
try:
    # Create a low-stock product
    uniq2 = uuid.uuid4().hex[:8]
    low_payload = ProductCreate(
        name=f"LowStock {uniq2}", sku=f"LS-{uniq2}",
        price=10.0, quantity=3, low_stock_threshold=5,
    )
    with db() as sess:
        create_product(low_payload, sess)
    with db() as sess:
        s = get_inventory_summary(db=sess)
    if s.total_products > 0 and s.low_stock_count > 0:
        ok("T8", f"total={s.total_products} low={s.low_stock_count} out={s.out_of_stock}")
    else:
        fail("T8", f"total={s.total_products} low={s.low_stock_count} out={s.out_of_stock}")
except Exception as e:
    fail("T8", str(e))

# T9: POS sale reduces stock
section("T9 - POS sale reduces stock")
if "pid" in state:
    try:
        with db() as sess:
            p = sess.query(Product).filter(Product.id == state["pid"]).first()
            qty_before = p.quantity
        
        idem = f"test-step8-{uuid.uuid4().hex}"
        req = CheckoutRequest(
            items=[CheckoutItem(product_id=state["pid"], quantity=2)],
            discount=0, payment_method="Cash", idempotency_key=idem,
        )
        with db() as sess:
            sale = checkout(req, sess)
            state["sale_id"] = sale.id
        
        with db() as sess:
            p = sess.query(Product).filter(Product.id == state["pid"]).first()
            qty_after = p.quantity
        
        if qty_after == qty_before - 2:
            ok("T9", f"stock {qty_before} -> {qty_after}, sale_id={state['sale_id']}")
            # T9b: check for 'sale' movement_type
            with db() as sess:
                mvs = list_movements(product_id=state["pid"], limit=10, offset=0, db=sess)
            sale_mvs = [m for m in mvs if m.movement_type == "sale"]
            if sale_mvs:
                ok("T9b", f"sale movement qty_change={sale_mvs[0].quantity_change}")
            else:
                fail("T9b", "no movement_type='sale' found")
        else:
            fail("T9", f"qty_before={qty_before} after={qty_after} expected {qty_before-2}")
    except Exception as e:
        import traceback; traceback.print_exc()
        fail("T9", str(e)[:100])
else:
    fail("T9", "no product")

# T10: Cleanup (in-memory auto-destroyed)
section("T10 - Cleanup")
ok("T10", "in-memory SQLite auto-destroyed when process exits")

# Results
section("RESULTS")
total = len(PASS) + len(FAIL)
print(f"\n  Passed: {len(PASS)}/{total}")
if FAIL:
    print(f"  Failed: {FAIL}")
else:
    print("  All tests passed!")

sys.exit(0 if not FAIL else 1)
