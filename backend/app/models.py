"""
models.py — SQLAlchemy ORM models
==================================
Tables:  products · sales · sale_items · stock_movements
Step 8:  Added cost_price, low_stock_threshold to Product
         Added movement_type, quantity_change, user_id, reference_id to StockMovement
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base


# ── Product ────────────────────────────────────────────────────────────────────
class Product(Base):
    __tablename__ = "products"

    id                  = Column(Integer, primary_key=True, index=True)
    name                = Column(String(200), nullable=False, index=True)
    sku                 = Column(String(100), nullable=True,  index=True, unique=True)
    category            = Column(String(100), nullable=True,  index=True)
    description         = Column(Text,        nullable=True)
    price               = Column(Float,       nullable=False)              # selling price
    cost_price          = Column(Float,       nullable=True,  default=0.0) # Step 8: purchase cost
    quantity            = Column(Integer,     nullable=False, default=0)
    low_stock_threshold = Column(Integer,     nullable=True,  default=10)  # Step 8: alert level
    unit                = Column(String(50),  nullable=True,  default="pcs")
    created_at          = Column(DateTime(timezone=True),
                                 default=lambda: datetime.now(timezone.utc))
    updated_at          = Column(DateTime(timezone=True),
                                 default=lambda: datetime.now(timezone.utc),
                                 onupdate=lambda: datetime.now(timezone.utc))

    sale_items  = relationship("SaleItem", back_populates="product")

    def __repr__(self):
        return f"<Product id={self.id} name='{self.name}' sku='{self.sku}'>"

    @property
    def stock_status(self) -> str:
        """Return 'out', 'low', or 'ok' based on quantity vs threshold."""
        if self.quantity == 0:
            return "out"
        threshold = self.low_stock_threshold or 10
        if self.quantity <= threshold:
            return "low"
        return "ok"


# ── Sale ───────────────────────────────────────────────────────────────────────
class Sale(Base):
    """One completed billing transaction / invoice."""

    __tablename__ = "sales"

    id              = Column(Integer, primary_key=True, index=True)
    customer_name   = Column(String(200), nullable=True,  default=None,
                             doc="Walk-in customer name (optional)")
    subtotal        = Column(Float, nullable=False, default=0.0,
                             doc="Sum of all line totals before discount")
    discount        = Column(Float, nullable=False, default=0.0,
                             doc="Flat discount in INR applied to this bill")
    total_amount    = Column(Float, nullable=False, default=0.0,
                             doc="Final bill amount = subtotal − discount")
    payment_method  = Column(String(50), nullable=True, default="Cash",
                             doc="Cash / UPI / Card / Other")
    note            = Column(Text, nullable=True)
    # Idempotency key: client-generated UUID to prevent duplicate checkout submissions
    idempotency_key = Column(String(100), nullable=True, unique=True, index=True)
    created_at      = Column(DateTime(timezone=True),
                             default=lambda: datetime.now(timezone.utc))

    items = relationship("SaleItem", back_populates="sale",
                         cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Sale id={self.id} total={self.total_amount}>"


# ── SaleItem ───────────────────────────────────────────────────────────────────
class SaleItem(Base):
    """One line item inside a Sale — price is snapshotted at sale time."""

    __tablename__ = "sale_items"

    id           = Column(Integer, primary_key=True, index=True)
    sale_id      = Column(Integer, ForeignKey("sales.id"), nullable=False, index=True)
    product_id   = Column(Integer, ForeignKey("products.id"), nullable=False)
    product_name = Column(String(200), nullable=False,
                          doc="Snapshot of product name at sale time")
    product_sku  = Column(String(100), nullable=True,
                          doc="Snapshot of SKU at sale time")
    quantity     = Column(Float,  nullable=False, default=1)
    unit_price   = Column(Float,  nullable=False,
                          doc="Price per unit at sale time (snapshot)")
    line_total   = Column(Float,  nullable=False,
                          doc="unit_price × quantity")

    sale    = relationship("Sale",    back_populates="items")
    product = relationship("Product", back_populates="sale_items")

    def __repr__(self):
        return (f"<SaleItem sale={self.sale_id} "
                f"product='{self.product_name}' qty={self.quantity}>")


# ── StockMovement ──────────────────────────────────────────────────────────────
class StockMovement(Base):
    """
    Audit log for every stock change.

    movement_type  : 'sale' | 'adjustment_in' | 'adjustment_out' | 'void' | 'initial'
    quantity_change: positive = stock added; negative = stock removed
    direction      : legacy field kept for backward compat ('in' | 'out')
    """
    __tablename__ = "stock_movements"

    id              = Column(Integer, primary_key=True, index=True)
    product_id      = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    sale_id         = Column(Integer, ForeignKey("sales.id"),    nullable=True,  index=True)
    # Step 7 legacy fields (preserved)
    direction       = Column(String(5),  nullable=True)    # 'in' | 'out'
    quantity        = Column(Float,      nullable=True)     # legacy: unsigned magnitude
    # Step 8 new fields
    movement_type   = Column(String(30), nullable=True)    # 'sale','adjustment_in', etc.
    quantity_change = Column(Float,      nullable=True)    # signed: +add / -remove
    user_id         = Column(Integer,    nullable=True)    # future auth
    reference_id    = Column(String(100),nullable=True)    # e.g. PO number, note ref
    reason          = Column(String(200), nullable=True)
    created_at      = Column(DateTime(timezone=True),
                             default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return (f"<StockMovement product={self.product_id} "
                f"type={self.movement_type} Δ{self.quantity_change}>")
