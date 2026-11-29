"""
routers/inventory.py — Inventory Management API
================================================

GET  /api/inventory/summary       → KPI cards (totals, low-stock, out-of-stock)
POST /api/inventory/adjustments   → Manual stock adjustment (add or reduce)
GET  /api/inventory/movements     → Paginated stock movement history
"""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models   import Product, StockMovement
from app.schemas  import (
    InventorySummary,
    StockAdjustmentRequest,
    StockMovementOut,
    MessageResponse,
)

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


# ── GET /api/inventory/summary ────────────────────────────────────────────────
@router.get(
    "/summary",
    response_model=InventorySummary,
    summary="Inventory KPI summary",
)
def get_inventory_summary(db: Session = Depends(get_db)):
    """
    Returns:
      total_products    — count of all products
      total_stock_units — sum of all stock quantities
      low_stock_count   — products with 0 < qty ≤ threshold
      out_of_stock      — products with qty = 0
      total_stock_value — sum(price × quantity) across all products
    """
    products = db.query(Product).all()

    total_products    = len(products)
    total_stock_units = sum(p.quantity for p in products)
    out_of_stock      = sum(1 for p in products if p.quantity == 0)
    low_stock_count   = sum(
        1 for p in products
        if p.quantity > 0 and p.quantity <= (p.low_stock_threshold or 10)
    )
    total_stock_value = sum(p.price * p.quantity for p in products)

    return InventorySummary(
        total_products    = total_products,
        total_stock_units = total_stock_units,
        low_stock_count   = low_stock_count,
        out_of_stock      = out_of_stock,
        total_stock_value = round(total_stock_value, 2),
    )


# ── POST /api/inventory/adjustments ──────────────────────────────────────────
@router.post(
    "/adjustments",
    response_model=StockMovementOut,
    status_code=status.HTTP_201_CREATED,
    summary="Manual stock adjustment",
)
def adjust_stock(
    payload: StockAdjustmentRequest,
    db: Session = Depends(get_db),
):
    """
    Adjust stock for a product.

    - **adjustment_type**: 'add' or 'reduce'
    - **quantity**: must be > 0
    - **reason**: optional note (e.g. 'Received PO #123', 'Damaged goods')

    Rules:
      • Stock cannot go negative.
      • Every adjustment creates a StockMovement record.
      • quantity_change is positive for 'add', negative for 'reduce'.
    """
    product = (
        db.query(Product)
        .filter(Product.id == payload.product_id)
        .with_for_update()
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product ID {payload.product_id} not found.",
        )

    if payload.quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quantity must be greater than 0.",
        )

    if payload.adjustment_type == "add":
        quantity_change = payload.quantity
        movement_type   = "adjustment_in"
        direction       = "in"
        product.quantity += payload.quantity
    elif payload.adjustment_type == "reduce":
        if product.quantity < payload.quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Cannot reduce stock below zero. "
                    f"Current stock: {product.quantity}, "
                    f"Requested reduction: {payload.quantity}."
                ),
            )
        quantity_change = -payload.quantity
        movement_type   = "adjustment_out"
        direction       = "out"
        product.quantity -= payload.quantity
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="adjustment_type must be 'add' or 'reduce'.",
        )

    product.updated_at = datetime.now(timezone.utc)

    movement = StockMovement(
        product_id      = product.id,
        sale_id         = None,
        direction       = direction,
        quantity        = payload.quantity,          # legacy unsigned field
        movement_type   = movement_type,
        quantity_change = quantity_change,
        reference_id    = payload.reference_id,
        reason          = payload.reason or f"Manual {payload.adjustment_type}",
    )
    db.add(movement)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Stock adjustment failed. Please try again.",
        )

    db.refresh(movement)
    db.refresh(product)
    return movement


# ── GET /api/inventory/movements ──────────────────────────────────────────────
@router.get(
    "/movements",
    response_model=List[StockMovementOut],
    summary="Stock movement history",
)
def list_movements(
    product_id: Optional[int] = Query(default=None, description="Filter by product ID"),
    limit:      int           = Query(default=50,  ge=1, le=200),
    offset:     int           = Query(default=0,   ge=0),
    db:         Session       = Depends(get_db),
):
    """Return stock movements in reverse-chronological order."""
    q = db.query(StockMovement)
    if product_id:
        q = q.filter(StockMovement.product_id == product_id)
    movements = q.order_by(StockMovement.created_at.desc()).offset(offset).limit(limit).all()
    return movements
