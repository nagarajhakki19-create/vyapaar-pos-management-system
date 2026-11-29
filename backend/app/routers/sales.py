"""
routers/sales.py — Billing & Sales History endpoints
=====================================================

POST  /api/sales/checkout      → Complete a purchase (atomic DB transaction)
GET   /api/sales/              → Sales history list (paginated)
GET   /api/sales/{id}          → Full sale detail with line items
DELETE /api/sales/{id}         → Void / cancel a sale (restores stock)

Step 7 additions:
  • Idempotency key → prevents duplicate checkout submissions
  • StockMovement audit log → every stock change is recorded
  • Discount validation capped at subtotal (can never go negative)
  • Meaningful error messages (no raw DB errors exposed)
"""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models import Product, Sale, SaleItem, StockMovement
from app.schemas import (
    CheckoutRequest, SaleOut, SaleSummary, MessageResponse
)

router = APIRouter(prefix="/api/sales", tags=["Sales & Billing"])


def _round(value: float) -> float:
    """Round to 2 decimal places using ROUND_HALF_UP (banker-safe for money)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ── POST /api/sales/checkout ──────────────────────────────────────────────────
@router.post(
    "/checkout",
    response_model=SaleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Complete a sale (checkout)",
    description=(
        "Validates stock, calculates totals server-side, deducts stock, "
        "persists the sale and line items in one atomic transaction. "
        "Pass idempotency_key (UUID) to prevent duplicate submissions."
    ),
)
def checkout(payload: CheckoutRequest, db: Session = Depends(get_db)):
    """
    Atomic checkout flow:
      1. Idempotency check — return existing sale if key already used.
      2. Lock and validate every product (exists + sufficient stock).
      3. Compute backend subtotal (never trust frontend prices/totals).
      4. Apply and cap discount; ensure grand total ≥ 0.
      5. Create Sale + SaleItems + StockMovement records.
      6. Deduct stock atomically.
      7. Commit everything or rollback on any error.
    """

    # ── Step 1: Idempotency check ─────────────────────────────────────────────
    if payload.idempotency_key:
        existing = (
            db.query(Sale)
            .filter(Sale.idempotency_key == payload.idempotency_key)
            .first()
        )
        if existing:
            # Return the previously created sale — safe to retry
            return existing

    # ── Step 2: Validate all items (fail-fast before any writes) ─────────────
    validated = []  # list of (Product ORM obj, requested_qty)

    for item in payload.items:
        if item.quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Quantity must be at least 1 (got {item.quantity}).",
            )

        product = (
            db.query(Product)
            .filter(Product.id == item.product_id)
            .with_for_update()   # row-level lock — prevents race conditions
            .first()
        )
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product ID {item.product_id} not found.",
            )
        if product.quantity < item.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Insufficient stock for '{product.name}'. "
                    f"Requested: {item.quantity}, Available: {product.quantity}."
                ),
            )
        validated.append((product, item.quantity))

    # ── Step 3: Compute totals server-side ───────────────────────────────────
    subtotal = sum(
        Decimal(str(p.price)) * Decimal(str(qty))
        for p, qty in validated
    )
    raw_discount = Decimal(str(payload.discount))
    discount     = min(raw_discount, subtotal)   # cap — cannot exceed subtotal
    if discount < 0:
        discount = Decimal("0")
    total = subtotal - discount

    # ── Step 4: Create Sale record ───────────────────────────────────────────
    sale = Sale(
        customer_name   = payload.customer_name,
        subtotal        = _round(float(subtotal)),
        discount        = _round(float(discount)),
        total_amount    = _round(float(total)),
        payment_method  = (payload.payment_method or "Cash").strip(),
        note            = payload.note,
        idempotency_key = payload.idempotency_key,
    )
    db.add(sale)
    db.flush()   # get sale.id without committing yet

    # ── Step 5: Create SaleItems, deduct stock, log movements ────────────────
    for product, qty in validated:
        line = _round(float(Decimal(str(product.price)) * Decimal(str(qty))))
        db.add(SaleItem(
            sale_id      = sale.id,
            product_id   = product.id,
            product_name = product.name,
            product_sku  = product.sku,
            quantity     = qty,
            unit_price   = product.price,
            line_total   = line,
        ))
        # Stock movement audit log (Step 7 + Step 8 fields)
        db.add(StockMovement(
            product_id      = product.id,
            sale_id         = sale.id,
            direction       = "out",
            quantity        = qty,
            movement_type   = "sale",
            quantity_change = -qty,
            reason          = f"sale:#{sale.id}",
        ))
        # Deduct stock (safe — validated above with row lock)
        product.quantity   -= qty
        product.updated_at  = datetime.now(timezone.utc)

    # ── Step 6: Commit everything atomically ─────────────────────────────────
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # Likely a duplicate idempotency_key race condition
        if payload.idempotency_key and "idempotency_key" in str(exc):
            existing = (
                db.query(Sale)
                .filter(Sale.idempotency_key == payload.idempotency_key)
                .first()
            )
            if existing:
                return existing
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A duplicate transaction was detected. Please try again.",
        )
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Checkout failed. The transaction was rolled back. Please try again.",
        )

    db.refresh(sale)
    return sale


# ── GET /api/sales/ ───────────────────────────────────────────────────────────
@router.get(
    "/",
    response_model=List[SaleSummary],
    summary="List sales history",
)
def list_sales(
    limit:  int     = Query(default=50, ge=1, le=200),
    offset: int     = Query(default=0,  ge=0),
    db:     Session = Depends(get_db),
):
    """Return sales in reverse-chronological order (newest first)."""
    sales = (
        db.query(Sale)
        .order_by(Sale.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        SaleSummary(
            id             = s.id,
            customer_name  = s.customer_name,
            total_amount   = s.total_amount,
            payment_method = s.payment_method,
            item_count     = len(s.items),
            created_at     = s.created_at,
        )
        for s in sales
    ]


# ── GET /api/sales/{id} ───────────────────────────────────────────────────────
@router.get(
    "/{sale_id}",
    response_model=SaleOut,
    summary="Get full sale detail",
)
def get_sale(sale_id: int, db: Session = Depends(get_db)):
    """Return a sale with all its line items."""
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale ID {sale_id} not found.",
        )
    return sale


# ── DELETE /api/sales/{id} ────────────────────────────────────────────────────
@router.delete(
    "/{sale_id}",
    response_model=MessageResponse,
    summary="Void / cancel a sale",
    description="Deletes the sale and restores stock for all its items.",
)
def void_sale(sale_id: int, db: Session = Depends(get_db)):
    """
    Void a sale:
      - Restore stock for every SaleItem (with row-level locks).
      - Log a 'void' stock movement for each item.
      - Delete SaleItems (cascade) and Sale record.
    """
    sale = db.query(Sale).filter(Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sale ID {sale_id} not found.",
        )

    for item in sale.items:
        product = (
            db.query(Product)
            .filter(Product.id == item.product_id)
            .with_for_update()
            .first()
        )
        if product:
            product.quantity   += int(item.quantity)
            product.updated_at  = datetime.now(timezone.utc)
            # Log with sale_id=None so the FK doesn't block sale deletion
            db.add(StockMovement(
                product_id = product.id,
                sale_id    = None,
                direction  = "in",
                quantity   = item.quantity,
                reason     = f"void:sale#{sale_id}",
            ))

    # Null-out existing stock_movement references BEFORE deleting sale (FK-safe)
    db.query(StockMovement).filter(StockMovement.sale_id == sale_id).update(
        {"sale_id": None}, synchronize_session=False
    )
    db.flush()
    db.delete(sale)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Void operation failed. Please try again.",
        )

    return {"message": f"Sale #{sale_id} voided and stock restored."}
