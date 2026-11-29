"""
seed_demo_data.py
=================
VyapaarVoice POS — Demo Data Seeder
Populates the SQLite database with realistic Indian retail products,
sample sales transactions and inventory adjustments for hackathon demonstration.

SAFETY:
  - NEVER deletes or modifies existing records.
  - Skips any product whose SKU already exists (idempotent).
  - Skips demo sales if 3+ sales already exist (preserves existing data).

USAGE (run from the backend/ directory):
  python seed_demo_data.py
  python seed_demo_data.py --force-sales   # re-seed sales even if data exists
"""

import sys
import uuid
import argparse
from datetime import datetime, timedelta, timezone

# ── Bootstrap app models without starting a server ───────────────────────────
sys.path.insert(0, ".")
from app.database import SessionLocal, engine
from app.models import Base, Product, Sale, SaleItem, StockMovement

Base.metadata.create_all(bind=engine)

# ─────────────────────────────────────────────────────────────────────────────
# DEMO PRODUCTS  (realistic Indian retail shop inventory)
# ─────────────────────────────────────────────────────────────────────────────
DEMO_PRODUCTS = [
    # Grocery staples
    dict(name="Tata Salt",          sku="TATA-SALT-1KG",   category="Grocery",
         price=24.0,  cost_price=18.0, quantity=150, low_stock_threshold=20, unit="pcs"),
    dict(name="Ashirvaad Atta 5kg", sku="ASHV-ATTA-5KG",   category="Grocery",
         price=280.0, cost_price=230.0, quantity=60,  low_stock_threshold=10, unit="pcs"),
    dict(name="Fortune Sunflower Oil 1L", sku="FRTUNE-OIL-1L", category="Grocery",
         price=165.0, cost_price=130.0, quantity=45, low_stock_threshold=10, unit="pcs"),
    dict(name="India Gate Basmati Rice 1kg", sku="INDGT-RICE-1KG", category="Grocery",
         price=120.0, cost_price=90.0,  quantity=80, low_stock_threshold=15, unit="pcs"),
    dict(name="Tata Sugar 1kg",     sku="TATA-SUGR-1KG",   category="Grocery",
         price=48.0,  cost_price=38.0, quantity=100, low_stock_threshold=20, unit="pcs"),
    dict(name="MDH Chilli Powder",  sku="MDH-CHILLI-100G", category="Spices",
         price=55.0,  cost_price=40.0, quantity=70,  low_stock_threshold=10, unit="pcs"),
    dict(name="Everest Garam Masala", sku="EVST-GARAM-50G", category="Spices",
         price=72.0,  cost_price=52.0, quantity=50,  low_stock_threshold=10, unit="pcs"),

    # Dairy
    dict(name="Amul Butter 100g",   sku="AMUL-BTR-100G",   category="Dairy",
         price=58.0,  cost_price=46.0, quantity=40,  low_stock_threshold=8,  unit="pcs"),
    dict(name="Amul Gold Milk 1L",  sku="AMUL-MILK-1L",    category="Dairy",
         price=66.0,  cost_price=55.0, quantity=30,  low_stock_threshold=10, unit="pcs"),
    dict(name="Amul Paneer 200g",   sku="AMUL-PNEER-200G", category="Dairy",
         price=92.0,  cost_price=72.0, quantity=25,  low_stock_threshold=5,  unit="pcs"),

    # Beverages
    dict(name="Red Label Tea 250g", sku="REDLBL-TEA-250G",  category="Beverages",
         price=160.0, cost_price=125.0, quantity=55, low_stock_threshold=10, unit="pcs"),
    dict(name="Bru Instant Coffee", sku="BRU-COFF-50G",     category="Beverages",
         price=115.0, cost_price=88.0,  quantity=35, low_stock_threshold=8,  unit="pcs"),
    dict(name="Tropicana Orange 1L", sku="TRPC-OJ-1L",      category="Beverages",
         price=99.0,  cost_price=74.0,  quantity=20, low_stock_threshold=5,  unit="pcs"),

    # Snacks
    dict(name="Lays Classic Salted", sku="LAYS-CLSC-26G",   category="Snacks",
         price=20.0,  cost_price=14.0,  quantity=120, low_stock_threshold=20, unit="pcs"),
    dict(name="Britannia Good Day",  sku="BRIT-GD-100G",    category="Snacks",
         price=30.0,  cost_price=22.0,  quantity=90,  low_stock_threshold=15, unit="pcs"),
    dict(name="Haldiram Namkeen",    sku="HLDRM-NK-200G",   category="Snacks",
         price=85.0,  cost_price=62.0,  quantity=65,  low_stock_threshold=10, unit="pcs"),

    # Personal care
    dict(name="Colgate MaxFresh",   sku="COLGT-MXFR-150G",  category="Personal Care",
         price=68.0,  cost_price=50.0,  quantity=50, low_stock_threshold=10, unit="pcs"),
    dict(name="Lifebuoy Soap 100g", sku="LFBUY-SOAP-100G",  category="Personal Care",
         price=28.0,  cost_price=20.0,  quantity=80, low_stock_threshold=15, unit="pcs"),
    dict(name="Head & Shoulders Shampoo 180ml", sku="HNS-SHMP-180ML", category="Personal Care",
         price=199.0, cost_price=152.0, quantity=30, low_stock_threshold=5,  unit="pcs"),

    # Low-stock items (for demo of alerts)
    dict(name="Maggi Noodles 70g",  sku="MAGGI-NLD-70G",    category="Snacks",
         price=15.0,  cost_price=10.0,  quantity=8,  low_stock_threshold=10, unit="pcs"),
    dict(name="Parle-G Biscuit",    sku="PRLG-BSC-100G",    category="Snacks",
         price=10.0,  cost_price=7.0,   quantity=0,  low_stock_threshold=10, unit="pcs"),
]


# ─────────────────────────────────────────────────────────────────────────────
# DEMO SALES  (spread over last 7 days for chart data)
# ─────────────────────────────────────────────────────────────────────────────
# Format: (days_ago, payment_method, discount, [(sku, qty), ...])
DEMO_SALES_TEMPLATE = [
    (0, "Cash",   0.0,  [("TATA-SALT-1KG", 2), ("ASHV-ATTA-5KG", 1), ("AMUL-BTR-100G", 1)]),
    (0, "UPI",    20.0, [("FRTUNE-OIL-1L", 2), ("MDH-CHILLI-100G", 1), ("EVST-GARAM-50G", 1)]),
    (0, "Cash",   0.0,  [("LAYS-CLSC-26G", 3), ("BRIT-GD-100G", 2)]),
    (1, "Card",   50.0, [("INDGT-RICE-1KG", 2), ("TATA-SUGR-1KG", 1), ("REDLBL-TEA-250G", 1)]),
    (1, "UPI",    0.0,  [("AMUL-MILK-1L", 2), ("AMUL-PNEER-200G", 1)]),
    (2, "Cash",   0.0,  [("COLGT-MXFR-150G", 1), ("LFBUY-SOAP-100G", 2), ("HNS-SHMP-180ML", 1)]),
    (2, "Cash",   10.0, [("BRIT-GD-100G", 3), ("HLDRM-NK-200G", 1), ("LAYS-CLSC-26G", 2)]),
    (3, "UPI",    0.0,  [("BRU-COFF-50G", 1), ("REDLBL-TEA-250G", 2)]),
    (3, "Card",   100.0,[("ASHV-ATTA-5KG", 2), ("FRTUNE-OIL-1L", 1), ("TATA-SUGR-1KG", 2)]),
    (4, "Cash",   0.0,  [("AMUL-BTR-100G", 2), ("AMUL-MILK-1L", 3)]),
    (5, "UPI",    30.0, [("TRPC-OJ-1L", 2), ("BRU-COFF-50G", 1)]),
    (6, "Cash",   0.0,  [("LAYS-CLSC-26G", 5), ("MAGGI-NLD-70G", 2), ("BRIT-GD-100G", 2)]),
]


def seed_products(sess):
    """Insert demo products, skipping any with existing SKU."""
    added = skipped = 0
    existing_skus = {r[0] for r in sess.query(Product.sku).all()}
    for p in DEMO_PRODUCTS:
        if p["sku"] in existing_skus:
            skipped += 1
            continue
        sess.add(Product(
            name=p["name"], sku=p["sku"], category=p["category"],
            price=p["price"], cost_price=p.get("cost_price", 0.0),
            quantity=p["quantity"], low_stock_threshold=p.get("low_stock_threshold", 10),
            unit=p.get("unit", "pcs"),
        ))
        added += 1
    sess.commit()
    print(f"  Products: {added} added, {skipped} skipped (SKU already exists)")
    return added


def seed_sales(sess, force=False):
    """Insert demo sales. Skips if 3+ sales already exist (unless --force-sales)."""
    existing_count = sess.query(Sale).count()
    if existing_count >= 3 and not force:
        print(f"  Sales: skipped — {existing_count} sales already exist "
              f"(use --force-sales to override)")
        return 0

    # Build SKU → product map
    products = {p.sku: p for p in sess.query(Product).all()}
    added = 0
    now = datetime.now(timezone.utc)

    for days_ago, payment_method, discount, items_def in DEMO_SALES_TEMPLATE:
        sale_time = now - timedelta(days=days_ago, hours=added % 8, minutes=added * 7 % 60)

        # Validate all items exist + stock available
        line_items = []
        skip_sale = False
        for sku, qty in items_def:
            prod = products.get(sku)
            if prod is None:
                print(f"  ⚠  SKU not found: {sku} — skipping this sale")
                skip_sale = True
                break
            if prod.quantity < qty:
                qty = prod.quantity   # reduce to whatever is available
            if qty == 0:
                skip_sale = True
                break
            line_items.append((prod, qty))
        if skip_sale:
            continue

        # Compute totals
        subtotal = sum(p.price * q for p, q in line_items)
        disc = min(discount, subtotal)
        total = round(subtotal - disc, 2)

        sale = Sale(
            subtotal=round(subtotal, 2),
            discount=round(disc, 2),
            total_amount=total,
            payment_method=payment_method,
            idempotency_key=str(uuid.uuid4()),
            created_at=sale_time,
        )
        sess.add(sale)
        sess.flush()

        for prod, qty in line_items:
            line_total = round(prod.price * qty, 2)
            sess.add(SaleItem(
                sale_id=sale.id,
                product_id=prod.id,
                product_name=prod.name,
                product_sku=prod.sku,
                quantity=qty,
                unit_price=prod.price,
                line_total=line_total,
            ))
            sess.add(StockMovement(
                product_id=prod.id,
                sale_id=sale.id,
                direction="out",
                quantity=qty,
                movement_type="sale",
                quantity_change=-qty,
                reason=f"Demo sale #{sale.id}",
            ))
            # Deduct stock
            prod.quantity -= qty
            products[prod.sku] = prod   # reflect updated qty for next sale

        sess.commit()
        added += 1

    print(f"  Sales: {added} demo transactions created")
    return added


def print_summary(sess):
    """Print a summary of the current DB state."""
    prod_count  = sess.query(Product).count()
    sale_count  = sess.query(Sale).count()
    item_count  = sess.query(SaleItem).count()
    mv_count    = sess.query(StockMovement).count()
    total_rev   = sess.query(Sale).with_entities(
        __import__("sqlalchemy").func.sum(Sale.total_amount)
    ).scalar() or 0
    low_stock   = sess.query(Product).filter(
        Product.quantity > 0, Product.quantity <= Product.low_stock_threshold
    ).count()
    out_of_stock = sess.query(Product).filter(Product.quantity == 0).count()

    print("\n── Database summary ─────────────────────────")
    print(f"  Products       : {prod_count}")
    print(f"  Sales          : {sale_count}  (₹{total_rev:,.2f} total revenue)")
    print(f"  Sale items     : {item_count}")
    print(f"  Stock movements: {mv_count}")
    print(f"  Low-stock      : {low_stock}")
    print(f"  Out-of-stock   : {out_of_stock}")
    print("─────────────────────────────────────────────")


def main():
    parser = argparse.ArgumentParser(description="Seed demo data for VyapaarVoice POS")
    parser.add_argument("--force-sales", action="store_true",
                        help="Re-create demo sales even if data already exists")
    args = parser.parse_args()

    print("\n🌱  VyapaarVoice POS — Demo Data Seeder")
    print("=" * 45)

    sess = SessionLocal()
    try:
        print("\n[1/2] Seeding products …")
        seed_products(sess)

        print("\n[2/2] Seeding sales transactions …")
        seed_sales(sess, force=args.force_sales)

        print_summary(sess)
        print("\n✅  Done! Launch the app and open http://localhost:5173\n")
    except Exception as exc:
        sess.rollback()
        print(f"\n❌  Error during seeding: {exc}")
        raise
    finally:
        sess.close()


if __name__ == "__main__":
    main()
