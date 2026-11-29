"""
routers/products.py — All product-related API endpoints
========================================================

Endpoints
---------
  POST   /api/products/           → Add a new product
  GET    /api/products/           → List all products (optional ?search=&category=)
  GET    /api/products/categories → List distinct categories
  GET    /api/products/{id}       → Get a single product by ID
  PUT    /api/products/{id}       → Update a product (partial update OK)
  DELETE /api/products/{id}       → Delete a product

All routes are prefixed with '/api/products' in main.py.
"""

from typing import List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import ProductCreate, ProductUpdate, ProductOut, MessageResponse

router = APIRouter(
    prefix="/api/products",
    tags=["Products"],
)


# ---------------------------------------------------------------------------
# POST /api/products/  — Add a new product
# ---------------------------------------------------------------------------
@router.post(
    "/",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a new product",
)
def add_product(product_in: ProductCreate, db: Session = Depends(get_db)):
    """
    Create a new product record.

    - **name**: required, must be unique (case-insensitive)
    - **sku**: optional, must be unique if provided
    - **category**: optional free-text category label
    - **price**: required, must be > 0
    - **quantity**: optional, defaults to 0
    - **unit**: optional, defaults to 'pcs'
    """
    # Duplicate name check (case-insensitive)
    if db.query(Product).filter(Product.name.ilike(product_in.name)).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A product named '{product_in.name}' already exists.",
        )

    # Duplicate SKU check
    if product_in.sku:
        if db.query(Product).filter(Product.sku == product_in.sku).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A product with SKU '{product_in.sku}' already exists.",
            )

    new_product = Product(**product_in.model_dump())
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    # Populate computed stock_status before returning
    new_product.stock_status = new_product.stock_status
    return new_product


# ---------------------------------------------------------------------------
# GET /api/products/search  — Alias for search (Step 7 requirement)
# IMPORTANT: declared BEFORE /{product_id} to avoid path collision
# ---------------------------------------------------------------------------
@router.get(
    "/search",
    response_model=List[ProductOut],
    summary="Search products by name or SKU",
)
def search_products(
    q:        Optional[str] = Query(default=None, description="Search term (name or SKU)"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    db: Session = Depends(get_db),
):
    """Convenience alias — identical to GET /api/products/?search=q&category=c"""
    return list_products(search=q, category=category, db=db)


# ---------------------------------------------------------------------------
# GET /api/products/categories  — List distinct categories
# IMPORTANT: this route must be declared BEFORE /{product_id}
# ---------------------------------------------------------------------------
@router.get(
    "/categories",
    response_model=List[str],
    summary="List all product categories",
)
def list_categories(db: Session = Depends(get_db)):
    """Return a sorted list of distinct non-null categories in use."""
    rows = (
        db.query(Product.category)
        .filter(Product.category.isnot(None))
        .distinct()
        .order_by(Product.category)
        .all()
    )
    return [r[0] for r in rows]


# ---------------------------------------------------------------------------
# GET /api/products/  — List all products
# ---------------------------------------------------------------------------
@router.get(
    "/",
    response_model=List[ProductOut],
    summary="List all products",
)
def list_products(
    search: Optional[str] = Query(
        default=None,
        description="Filter by name, SKU, or category (case-insensitive contains)",
    ),
    category: Optional[str] = Query(
        default=None,
        description="Filter by exact category name",
    ),
    db: Session = Depends(get_db),
):
    """
    Return every product in the inventory, sorted by name.

    - **?search=rice**     → matches name, SKU, or category containing 'rice'
    - **?category=Grocery** → exact category filter (stackable with search)
    """
    query = db.query(Product)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            Product.name.ilike(term)
            | Product.sku.ilike(term)
            | Product.category.ilike(term)
        )

    if category:
        query = query.filter(Product.category.ilike(category.strip()))

    return query.order_by(Product.name).all()


# ---------------------------------------------------------------------------
# GET /api/products/{id}  — Get single product
# ---------------------------------------------------------------------------
@router.get(
    "/{product_id}",
    response_model=ProductOut,
    summary="Get product by ID",
)
def get_product(product_id: int, db: Session = Depends(get_db)):
    """Return one product by its primary key."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )
    return product


# ---------------------------------------------------------------------------
# PUT /api/products/{id}  — Update a product
# ---------------------------------------------------------------------------
@router.put(
    "/{product_id}",
    response_model=ProductOut,
    summary="Update a product",
)
def update_product(
    product_id: int,
    product_in: ProductUpdate,
    db: Session = Depends(get_db),
):
    """Partial update — send only the fields you want to change."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )

    update_data = product_in.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No fields provided to update. Send at least one field.",
        )

    # Duplicate name check
    if "name" in update_data:
        dup = (
            db.query(Product)
            .filter(Product.name.ilike(update_data["name"]), Product.id != product_id)
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another product named '{update_data['name']}' already exists.",
            )

    # Duplicate SKU check
    if "sku" in update_data and update_data["sku"]:
        dup_sku = (
            db.query(Product)
            .filter(Product.sku == update_data["sku"], Product.id != product_id)
            .first()
        )
        if dup_sku:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another product with SKU '{update_data['sku']}' already exists.",
            )

    for field, value in update_data.items():
        setattr(product, field, value)

    product.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(product)
    return product


# ---------------------------------------------------------------------------
# DELETE /api/products/{id}  — Delete a product
# ---------------------------------------------------------------------------
@router.delete(
    "/{product_id}",
    response_model=MessageResponse,
    summary="Delete a product",
)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """Delete a product by its ID."""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found.",
        )

    name = product.name
    db.delete(product)
    db.commit()
    return {"message": f"Product '{name}' (ID: {product_id}) deleted successfully."}
