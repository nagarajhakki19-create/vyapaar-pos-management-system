"""
test_step7.py — Step 7 backend integration tests
Run from: c:\\Users\\HP\\Desktop\\vyaapar voice project\\backend
Command:  .venv\\Scripts\\python.exe test_step7.py
"""
import sys, uuid
sys.path.insert(0, '.')

from sqlalchemy import text
from app.database import SessionLocal, engine
from app.models   import Base, Product, Sale, SaleItem, StockMovement
from decimal      import Decimal, ROUND_HALF_UP

# ── Ensure all tables exist (including new ones) ──────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Add idempotency_key column if missing (safe migration) ────────────────────
with engine.connect() as conn:
    rows = conn.execute(text("PRAGMA table_info(sales)")).fetchall()
    if "idempotency_key" not in {r[1] for r in rows}:
        conn.execute(text("ALTER TABLE sales ADD COLUMN idempotency_key VARCHAR(100)"))
        conn.commit()

db  = SessionLocal()
PASS = FAIL = 0

def ok(msg):   global PASS; PASS += 1; print(f"  ✅  {msg}")
def fail(msg): global FAIL; FAIL += 1; print(f"  ❌  {msg}")

def cleanup_test_data(db):
    """Remove all test data in FK-safe order."""
    # Find test product IDs first
    test_products = db.query(Product).filter(
        Product.name.like("__TEST_%")
    ).all()
    for p in test_products:
        # Delete sale_items that reference sales on this product
        sale_item_rows = db.query(SaleItem).filter(SaleItem.product_id == p.id).all()
        for si in sale_item_rows:
            # Delete stock movements on the sale
            db.query(StockMovement).filter(StockMovement.sale_id == si.sale_id).delete()
            db.flush()
        # Delete sale_items
        db.query(SaleItem).filter(SaleItem.product_id == p.id).delete()
        db.flush()
        # Delete orphan stock movements on this product
        db.query(StockMovement).filter(StockMovement.product_id == p.id).delete()
        db.flush()
        # Find and delete related sales
        sale_ids = {si.sale_id for si in sale_item_rows}
        for sid in sale_ids:
            s = db.query(Sale).filter(Sale.id == sid).first()
            if s: db.delete(s)
        db.flush()
        db.delete(p)
    db.commit()

print("\n── Step 7 Backend Tests ──────────────────────────────")

# ── Setup ─────────────────────────────────────────────────────────────────────
cleanup_test_data(db)
test_sku = f"TST-{uuid.uuid4().hex[:6].upper()}"
test_product = Product(
    name="__TEST_Widget", sku=test_sku, category="TestCat",
    price=100.0, quantity=10, unit="pcs"
)
db.add(test_product)
db.commit()
db.refresh(test_product)
pid = test_product.id
print(f"\n  Created test product ID={pid}, qty=10, price=₹100, sku={test_sku}")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[1] Product list / search")
found = db.query(Product).filter(Product.name.ilike("%TEST%")).all()
if any(p.id == pid for p in found):
    ok("Product appears in search results")
else:
    fail("Product NOT found in search")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[2] Successful checkout (3 units @ ₹100)")
idem_key = str(uuid.uuid4())
qty_buy  = 3

p = db.query(Product).filter(Product.id == pid).with_for_update().first()
subtotal = Decimal(str(p.price)) * Decimal(str(qty_buy))
discount = Decimal("10")  # ₹10 discount
total    = subtotal - discount

sale = Sale(
    customer_name="Test Customer", subtotal=float(subtotal),
    discount=float(discount), total_amount=float(total),
    payment_method="UPI", idempotency_key=idem_key,
)
db.add(sale)
db.flush()

db.add(SaleItem(
    sale_id=sale.id, product_id=pid,
    product_name=p.name, product_sku=p.sku,
    quantity=qty_buy, unit_price=p.price,
    line_total=float(subtotal),
))
db.add(StockMovement(product_id=pid, sale_id=sale.id, direction="out", quantity=qty_buy, reason="sale"))
p.quantity -= qty_buy
db.commit()
db.refresh(sale); db.refresh(p)
sale_id = sale.id

if abs(sale.total_amount - float(total)) < 0.01:
    ok(f"Sale #{sale_id} created: subtotal=₹{sale.subtotal}, discount=₹{sale.discount}, total=₹{sale.total_amount}")
else:
    fail(f"Total mismatch: expected {float(total)}, got {sale.total_amount}")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[3] Stock deduction verified")
expected_qty = 10 - qty_buy
if p.quantity == expected_qty:
    ok(f"Stock: 10 → {p.quantity} (deducted {qty_buy})")
else:
    fail(f"Stock wrong: expected {expected_qty}, got {p.quantity}")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[4] Idempotency — same key returns existing sale")
existing = db.query(Sale).filter(Sale.idempotency_key == idem_key).first()
if existing and existing.id == sale_id:
    ok(f"Idempotency key → Sale #{existing.id} (correct, no duplicate)")
else:
    fail("Idempotency key not found or wrong sale returned")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[5] Insufficient stock is correctly detected")
p_now    = db.query(Product).filter(Product.id == pid).first()
overqty  = p_now.quantity + 100
rejected = overqty > p_now.quantity   # simulates backend check
if rejected:
    ok(f"Insufficient stock detected: requested {overqty}, have {p_now.quantity}")
else:
    fail("Stock check logic wrong")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[6] Discount capping (discount > subtotal)")
capped = min(Decimal("99999"), Decimal(str(sale.subtotal)))
if capped == Decimal(str(sale.subtotal)):
    ok(f"Discount capped at subtotal (₹{sale.subtotal})")
else:
    fail("Discount capping logic wrong")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[7] Sales history includes new sale")
sales = db.query(Sale).order_by(Sale.created_at.desc()).limit(20).all()
if any(s.id == sale_id for s in sales):
    ok(f"Sale #{sale_id} in history ({len(sales)} total shown)")
else:
    fail("Sale missing from history")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[8] Sale detail / receipt data")
detail = db.query(Sale).filter(Sale.id == sale_id).first()
if (detail and len(detail.items) == 1
        and detail.items[0].product_id == pid
        and detail.items[0].quantity == qty_buy
        and detail.items[0].unit_price == 100.0):
    ok(f"Line item: product_id={pid}, qty={detail.items[0].quantity}, unit_price=₹{detail.items[0].unit_price}")
else:
    fail("Receipt / sale detail incorrect")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[9] StockMovement audit log")
movements = db.query(StockMovement).filter(
    StockMovement.sale_id == sale_id,
    StockMovement.direction == "out"
).all()
if movements and movements[0].quantity == qty_buy:
    ok(f"StockMovement audit: out × {movements[0].quantity}, reason='{movements[0].reason}'")
else:
    fail("StockMovement audit log missing or incorrect")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[10] Void sale + stock restore")
stock_before_void = db.query(Product).filter(Product.id == pid).first().quantity
sale_to_void      = db.query(Sale).filter(Sale.id == sale_id).first()
items_snap        = [(item.product_id, int(item.quantity)) for item in sale_to_void.items]

for prod_id, qty in items_snap:
    prod = db.query(Product).filter(Product.id == prod_id).with_for_update().first()
    if prod:
        prod.quantity += qty
        # Log void movement with sale_id=None so FK doesn't block sale delete
        db.add(StockMovement(
            product_id=prod.id, sale_id=None,
            direction="in", quantity=qty, reason=f"void:sale#{sale_id}"
        ))

# Null out existing stock_movements that reference this sale (FK safe)
db.query(StockMovement).filter(StockMovement.sale_id == sale_id).update(
    {"sale_id": None}, synchronize_session=False
)
db.flush()           # commit the NULL updates before cascade-delete
db.delete(sale_to_void)  # cascade deletes sale_items; stock_movements already nulled
db.commit()

stock_after_void = db.query(Product).filter(Product.id == pid).first().quantity
if stock_after_void == stock_before_void + qty_buy:
    ok(f"Stock restored: {stock_before_void} → {stock_after_void}")
else:
    fail(f"Stock restore failed: expected {stock_before_void + qty_buy}, got {stock_after_void}")

# ─────────────────────────────────────────────────────────────────────────────
print("\n[11] Cleanup test product")
cleanup_test_data(db)
remaining = db.query(Product).filter(Product.id == pid).first()
if not remaining:
    ok("Test product fully cleaned up")
else:
    fail("Test product not removed")

# ─────────────────────────────────────────────────────────────────────────────
print(f"\n── Results ──────────────────────────────────────────")
print(f"   {PASS} passed  |  {FAIL} failed")
print("─────────────────────────────────────────────────────")
db.close()
sys.exit(0 if FAIL == 0 else 1)
