
from datetime import datetime
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from .. import models, schemas
from ..database import get_db
from ..deps import require_staff


router = APIRouter(
    prefix="/api/purchases",
    tags=["Purchases"],
)


# ---------------------------------------------------------
# Convert purchase model to response schema
# ---------------------------------------------------------

def _to_out(purchase: models.Purchase) -> schemas.PurchaseOut:

    out = schemas.PurchaseOut.model_validate(purchase)

    out.supplier_name = (
        purchase.supplier.name
        if purchase.supplier
        else None
    )

    for item_out, item in zip(out.items, purchase.items):

        item_out.product_name = (
            item.product.name
            if item.product
            else None
        )

    return out


# ---------------------------------------------------------
# Get all purchases
# ---------------------------------------------------------

@router.get(
    "",
    response_model=List[schemas.PurchaseOut],
)
def list_purchases(
    db: Session = Depends(get_db),
    _user=Depends(require_staff),
):

    purchases = (
        db.query(models.Purchase)
        .options(
            joinedload(models.Purchase.supplier),
            joinedload(models.Purchase.items)
            .joinedload(models.PurchaseItem.product),
        )
        .order_by(
            models.Purchase.purchase_date.desc()
        )
        .all()
    )

    return [
        _to_out(purchase)
        for purchase in purchases
    ]


# ---------------------------------------------------------
# Get purchase by ID
# ---------------------------------------------------------

@router.get(
    "/{purchase_id}",
    response_model=schemas.PurchaseOut,
)
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_staff),
):

    purchase = (
        db.query(models.Purchase)
        .options(
            joinedload(models.Purchase.supplier),
            joinedload(models.Purchase.items)
            .joinedload(models.PurchaseItem.product),
        )
        .filter(
            models.Purchase.id == purchase_id
        )
        .first()
    )

    if not purchase:
        raise HTTPException(
            status_code=404,
            detail="Purchase not found",
        )

    return _to_out(purchase)


# ---------------------------------------------------------
# Create purchase
# ---------------------------------------------------------

@router.post(
    "",
    response_model=schemas.PurchaseOut,
    status_code=status.HTTP_201_CREATED,
)
def create_purchase(
    payload: schemas.PurchaseCreate,
    db: Session = Depends(get_db),
    user=Depends(require_staff),
):

    # Validate purchase items
    if not payload.items:
        raise HTTPException(
            status_code=400,
            detail="A purchase needs at least one item",
        )

    # Validate supplier
    supplier = (
        db.query(models.Supplier)
        .filter(
            models.Supplier.id == payload.supplier_id
        )
        .first()
    )

    if not supplier:
        raise HTTPException(
            status_code=404,
            detail="Supplier not found",
        )

    # Prevent duplicate products
    quantities = {}

    for item in payload.items:

        if item.product_id <= 0:
            raise HTTPException(
                status_code=400,
                detail="Invalid product ID",
            )

        if item.quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="Purchase quantity must be greater than zero",
            )

        if item.unit_cost < 0:
            raise HTTPException(
                status_code=400,
                detail="Unit cost cannot be negative",
            )

        if item.product_id in quantities:
            raise HTTPException(
                status_code=400,
                detail=(
                    "A product cannot appear more than once "
                    "in the same purchase"
                ),
            )

        quantities[item.product_id] = item.quantity

    try:

        # Create purchase record
        purchase = models.Purchase(
            supplier_id=payload.supplier_id,
            recorded_by=user.id,
            purchase_date=datetime.utcnow(),
            total_amount=0.0,
            notes=payload.notes,
            reference_no="TEMP",
        )

        db.add(purchase)
        db.flush()

        # Generate purchase reference
        purchase.reference_no = (
            f"PO-{purchase.id:06d}"
        )

        # Lock products in consistent order
        locked_products = {}

        for product_id in sorted(quantities):

            product = (
                db.query(models.Product)
                .filter(
                    models.Product.id == product_id
                )
                .with_for_update()
                .first()
            )

            if not product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {product_id} not found",
                )

            if (
                product.stock_quantity is None
                or product.stock_quantity < 0
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Product '{product.name}' "
                        "has invalid stock data"
                    ),
                )

            if not product.is_active:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Product '{product.name}' is inactive"
                    ),
                )

            locked_products[product_id] = product

        # Calculate purchase total
        total = Decimal("0.00")

        for item in payload.items:

            product = locked_products[item.product_id]

            quantity = item.quantity
            unit_cost = Decimal(str(item.unit_cost))

            subtotal = (
                unit_cost * quantity
            ).quantize(Decimal("0.01"))

            total += subtotal

            # Create purchase item
            purchase_item = models.PurchaseItem(
                purchase_id=purchase.id,
                product_id=product.id,
                quantity=quantity,
                unit_cost=float(unit_cost),
                subtotal=float(subtotal),
            )

            db.add(purchase_item)

            # Increase product stock
            product.stock_quantity += quantity

            # Update product cost price
            product.cost_price = float(unit_cost)

        # Update purchase total
        purchase.total_amount = float(
            total.quantize(Decimal("0.01"))
        )

        # Save everything together
        db.commit()

        db.refresh(purchase)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not create purchase",
        )

    # Reload purchase with relationships
    purchase = (
        db.query(models.Purchase)
        .options(
            joinedload(models.Purchase.supplier),
            joinedload(models.Purchase.items)
            .joinedload(models.PurchaseItem.product),
        )
        .filter(
            models.Purchase.id == purchase.id
        )
        .first()
    )

    if not purchase:
        raise HTTPException(
            status_code=500,
            detail="Purchase was created but could not be loaded",
        )

    return _to_out(purchase)
