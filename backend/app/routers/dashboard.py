"""
Stage 10 – Dashboard and Sales Analytics
Routes: /api/dashboard/*
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Product, Sale, SaleItem, StockMovement
from app.schemas import (
    DashboardSummary,
    SalesTrendPoint,
    TopProduct,
    SaleSummary,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


# ── Dependency ─────────────────────────────────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Helper: today as YYYY-MM-DD string ─────────────────────────────────────
def _today_str() -> str:
    return date.today().isoformat()


# ── GET /api/dashboard/summary ─────────────────────────────────────────────
@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(db: Session = Depends(get_db)):
    """
    Returns KPI counts:
    - total_revenue / total_transactions  → all completed sales
    - today_revenue / today_transactions  → sales on today's date
    - total_products                      → non-deleted products
    - low_stock_count / out_of_stock_count
    """
    today = _today_str()

    # Revenue & transaction totals (Sale has no status column — count ALL sales)
    all_sales = (
        db.query(
            func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue"),
            func.count(Sale.id).label("txn_count"),
        )
        .one()
    )

    # Today's revenue & transactions (SQLite strftime)
    today_sales = (
        db.query(
            func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue"),
            func.count(Sale.id).label("txn_count"),
        )
        .filter(
            func.strftime("%Y-%m-%d", Sale.created_at) == today,
        )
        .one()
    )

    # Product counts (no is_active column — count all products)
    total_products = (
        db.query(func.count(Product.id))
        .scalar()
        or 0
    )

    out_of_stock = (
        db.query(func.count(Product.id))
        .filter(Product.quantity <= 0)
        .scalar()
        or 0
    )

    low_stock = (
        db.query(func.count(Product.id))
        .filter(
            Product.quantity > 0,
            Product.quantity <= Product.low_stock_threshold,
        )
        .scalar()
        or 0
    )

    return DashboardSummary(
        total_revenue=float(all_sales.revenue),
        total_transactions=int(all_sales.txn_count),
        today_revenue=float(today_sales.revenue),
        today_transactions=int(today_sales.txn_count),
        total_products=int(total_products),
        low_stock_count=int(low_stock),
        out_of_stock_count=int(out_of_stock),
    )


# ── GET /api/dashboard/sales-trend ─────────────────────────────────────────
@router.get("/sales-trend", response_model=List[SalesTrendPoint])
def get_sales_trend(db: Session = Depends(get_db)):
    """
    Returns daily revenue & transaction count for the last 7 days.
    Always returns exactly 7 entries (zeros for days with no sales).
    """
    today = date.today()
    # Build a lookup of DB results keyed by date string
    rows = (
        db.query(
            func.strftime("%Y-%m-%d", Sale.created_at).label("sale_date"),
            func.coalesce(func.sum(Sale.total_amount), 0.0).label("revenue"),
            func.count(Sale.id).label("txn_count"),
        )
        .filter(
            func.strftime("%Y-%m-%d", Sale.created_at)
            >= (today - timedelta(days=6)).isoformat(),
        )
        .group_by("sale_date")
        .all()
    )

    lookup = {r.sale_date: (float(r.revenue), int(r.txn_count)) for r in rows}

    result = []
    for i in range(6, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        rev, txn = lookup.get(d, (0.0, 0))
        result.append(SalesTrendPoint(date=d, revenue=rev, transactions=txn))

    return result


# ── GET /api/dashboard/top-products ────────────────────────────────────────
@router.get("/top-products", response_model=List[TopProduct])
def get_top_products(db: Session = Depends(get_db)):
    """
    Top 5 products by total quantity sold (across all completed sales).
    """
    rows = (
        db.query(
            SaleItem.product_id,
            SaleItem.product_name,
            func.coalesce(func.sum(SaleItem.quantity), 0.0).label("total_qty"),
            func.coalesce(func.sum(SaleItem.line_total), 0.0).label("total_revenue"),
        )
        .join(Sale, Sale.id == SaleItem.sale_id)
        .group_by(SaleItem.product_id, SaleItem.product_name)
        .order_by(func.sum(SaleItem.quantity).desc())
        .limit(5)
        .all()
    )

    return [
        TopProduct(
            product_id=r.product_id,
            product_name=r.product_name,
            total_qty=float(r.total_qty),
            total_revenue=float(r.total_revenue),
        )
        for r in rows
    ]


# ── GET /api/dashboard/recent-sales ────────────────────────────────────────
@router.get("/recent-sales", response_model=List[SaleSummary])
def get_recent_sales(db: Session = Depends(get_db)):
    """
    Returns the 10 most recent sales (any status) for the dashboard feed.
    """
    sales = (
        db.query(Sale)
        .order_by(Sale.created_at.desc())
        .limit(10)
        .all()
    )

    result = []
    for s in sales:
        item_count = (
            db.query(func.count(SaleItem.id))
            .filter(SaleItem.sale_id == s.id)
            .scalar()
            or 0
        )
        result.append(
            SaleSummary(
                id=s.id,
                customer_name=s.customer_name,
                subtotal=float(s.subtotal or 0),
                discount=float(s.discount or 0),
                total_amount=float(s.total_amount or 0),
                payment_method=s.payment_method,
                note=s.note,
                item_count=int(item_count),
                created_at=s.created_at,
                status="completed",   # Sale model has no status column; treat all as completed
            )
        )

    return result
