"""
schemas.py — Pydantic v2 request / response models
===================================================
Step 8: Added InventorySummary, StockAdjustmentRequest, StockMovementOut
        Extended ProductCreate/Update/Out with cost_price, low_stock_threshold
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


# ══════════════════════════════════════════════════════════════════
# Product schemas
# ══════════════════════════════════════════════════════════════════

class ProductCreate(BaseModel):
    name:               str           = Field(..., min_length=1, max_length=200, examples=["Basmati Rice"])
    sku:                Optional[str] = Field(default=None, max_length=100, examples=["RICE-001"])
    category:           Optional[str] = Field(default=None, max_length=100)
    description:        Optional[str] = Field(default=None, max_length=1000)
    price:              float         = Field(..., gt=0,  examples=[50.0])
    cost_price:         Optional[float] = Field(default=None, ge=0, examples=[30.0])
    quantity:           int           = Field(default=0, ge=0, examples=[100])
    low_stock_threshold: Optional[int] = Field(default=10, ge=0, examples=[10])
    unit:               Optional[str] = Field(default="pcs", max_length=50)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Product name cannot be blank.")
        return v

    @field_validator("sku")
    @classmethod
    def sku_normalize(cls, v: Optional[str]) -> Optional[str]:
        if v:
            v = v.strip().upper()
        return v or None

    @field_validator("category")
    @classmethod
    def category_strip(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v and v.strip() else None

    @field_validator("unit")
    @classmethod
    def unit_strip(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else "pcs"


class ProductUpdate(BaseModel):
    name:               Optional[str]   = Field(default=None, min_length=1, max_length=200)
    sku:                Optional[str]   = Field(default=None, max_length=100)
    category:           Optional[str]   = Field(default=None, max_length=100)
    description:        Optional[str]   = Field(default=None, max_length=1000)
    price:              Optional[float] = Field(default=None, gt=0)
    cost_price:         Optional[float] = Field(default=None, ge=0)
    quantity:           Optional[int]   = Field(default=None, ge=0)
    low_stock_threshold: Optional[int]  = Field(default=None, ge=0)
    unit:               Optional[str]   = Field(default=None, max_length=50)

    @field_validator("name")
    @classmethod
    def name_strip(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Product name cannot be blank.")
        return v

    @field_validator("sku")
    @classmethod
    def sku_normalize(cls, v: Optional[str]) -> Optional[str]:
        if v:
            v = v.strip().upper()
        return v or None

    @field_validator("category")
    @classmethod
    def category_strip(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v and v.strip() else None


class ProductOut(BaseModel):
    id:                 int
    name:               str
    sku:                Optional[str]
    category:           Optional[str]
    description:        Optional[str]
    price:              float
    cost_price:         Optional[float]
    quantity:           int
    low_stock_threshold: Optional[int]
    unit:               Optional[str]
    stock_status:       Optional[str] = None   # computed: 'ok' | 'low' | 'out'
    created_at:         datetime
    updated_at:         datetime
    model_config = {"from_attributes": True}


# ══════════════════════════════════════════════════════════════════
# Sale / Billing schemas
# ══════════════════════════════════════════════════════════════════

class CheckoutItem(BaseModel):
    """One line item sent from the frontend during checkout."""
    product_id: int = Field(..., gt=0, description="ID of the product")
    quantity:   int = Field(..., gt=0, description="Quantity to purchase (must be ≥ 1)")


class CheckoutRequest(BaseModel):
    """
    Full checkout request body sent by the frontend.
    The backend re-validates prices and stock — never trust frontend totals.
    """
    items:           List[CheckoutItem] = Field(..., min_length=1)
    customer_name:   Optional[str]      = Field(default=None, max_length=200)
    discount:        float              = Field(default=0.0, ge=0,
                                               description="Flat discount in INR (≥ 0)")
    payment_method:  Optional[str]      = Field(default="Cash", max_length=50)
    note:            Optional[str]      = Field(default=None, max_length=500)
    idempotency_key: Optional[str]      = Field(
        default=None, max_length=100,
        description="Client-generated UUID to prevent duplicate submissions"
    )

    @field_validator("items")
    @classmethod
    def no_duplicate_products(cls, items: List[CheckoutItem]) -> List[CheckoutItem]:
        ids = [i.product_id for i in items]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate product IDs in items list.")
        return items

    @field_validator("customer_name")
    @classmethod
    def name_strip(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v and v.strip() else None


class SaleItemOut(BaseModel):
    """Single line item in a sale response."""
    id:           int
    product_id:   int
    product_name: str
    product_sku:  Optional[str]
    quantity:     float
    unit_price:   float
    line_total:   float
    model_config = {"from_attributes": True}


class SaleOut(BaseModel):
    """Full sale record returned after checkout or when listing history."""
    id:              int
    customer_name:   Optional[str]
    subtotal:        float
    discount:        float
    total_amount:    float
    payment_method:  Optional[str]
    note:            Optional[str]
    idempotency_key: Optional[str]
    created_at:      datetime
    items:           List[SaleItemOut]
    model_config = {"from_attributes": True}


class SaleSummary(BaseModel):
    """Lightweight sale row for the history list (no line items)."""
    id:             int
    customer_name:  Optional[str]
    subtotal:       float
    discount:       float
    total_amount:   float
    payment_method: Optional[str]
    note:           Optional[str]
    item_count:     int
    created_at:     datetime
    status:         Optional[str] = "completed"   # Stage 10: added for dashboard
    model_config = {"from_attributes": True}


class SalesSummaryStats(BaseModel):
    """KPI stats for the Sales History summary cards."""
    total_transactions:  int
    today_sales_count:   int
    today_revenue:       float
    total_revenue:       float
    avg_transaction:     float
    model_config = {"from_attributes": True}


# ══════════════════════════════════════════════════════════════════
# Inventory schemas  (Step 8)
# ══════════════════════════════════════════════════════════════════

class InventorySummary(BaseModel):
    """KPI summary returned by GET /api/inventory/summary."""
    total_products:    int
    total_stock_units: int
    low_stock_count:   int
    out_of_stock:      int
    total_stock_value: float


class StockAdjustmentRequest(BaseModel):
    """Body for POST /api/inventory/adjustments."""
    product_id:      int    = Field(..., gt=0)
    adjustment_type: str    = Field(..., description="'add' or 'reduce'")
    quantity:        int    = Field(..., gt=0, description="Must be > 0")
    reason:          Optional[str]  = Field(default=None, max_length=300)
    reference_id:    Optional[str]  = Field(default=None, max_length=100,
                                            description="PO number, transfer ref, etc.")

    @field_validator("adjustment_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in ("add", "reduce"):
            raise ValueError("adjustment_type must be 'add' or 'reduce'.")
        return v


class StockMovementOut(BaseModel):
    """Single stock movement record."""
    id:              int
    product_id:      int
    sale_id:         Optional[int]
    direction:       Optional[str]
    quantity:        Optional[float]
    movement_type:   Optional[str]
    quantity_change: Optional[float]
    reference_id:    Optional[str]
    reason:          Optional[str]
    created_at:      datetime
    model_config = {"from_attributes": True}


# ══════════════════════════════════════════════════════════════════
# Utility schemas
# ══════════════════════════════════════════════════════════════════

class HealthResponse(BaseModel):
    status:  str
    message: str


class MessageResponse(BaseModel):
    message: str


class ErrorResponse(BaseModel):
    detail: str


# ══════════════════════════════════════════════════════════════════════════════
# Stage 10 – Dashboard schemas
# ══════════════════════════════════════════════════════════════════════════════

class DashboardSummary(BaseModel):
    total_revenue:       float
    total_transactions:  int
    today_revenue:       float
    today_transactions:  int
    total_products:      int
    low_stock_count:     int
    out_of_stock_count:  int


class SalesTrendPoint(BaseModel):
    date:         str    # "YYYY-MM-DD"
    revenue:      float
    transactions: int


class TopProduct(BaseModel):
    product_id:    int
    product_name:  str
    total_qty:     float
    total_revenue: float
