"""Order browsing + status updates for the admin panel."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.deps import get_db, require_admin
from models.commerce import Customer, Order, OrderItem, OrderStatus, Product
from models.user import User
from schemas.commerce import (
    OrderItemOut,
    OrderListItem,
    OrderOut,
    OrderStatusUpdate,
)

router = APIRouter()


@router.get("", response_model=List[OrderListItem])
def list_orders(
    status: Optional[OrderStatus] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    q: Optional[str] = Query(default=None, description="Match on order number"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> List[OrderListItem]:
    qry = db.query(Order).options(joinedload(Order.customer), joinedload(Order.items))
    if status is not None:
        qry = qry.filter(Order.status == status)
    if customer_id is not None:
        qry = qry.filter(Order.customer_id == customer_id)
    if q:
        qry = qry.filter(Order.order_number.ilike(f"%{q}%"))
    rows = qry.order_by(desc(Order.placed_at)).offset(offset).limit(limit).all()

    return [
        OrderListItem(
            id=o.id,
            order_number=o.order_number,
            status=o.status,
            total_amount=o.total_amount,
            currency=o.currency,
            placed_at=o.placed_at,
            customer_id=o.customer_id,
            customer_name=(o.customer.name if o.customer else None),
            customer_email=(o.customer.email if o.customer else None),
            item_count=len(o.items or []),
        )
        for o in rows
    ]


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> OrderOut:
    o = (
        db.query(Order)
        .options(joinedload(Order.customer), joinedload(Order.items).joinedload(OrderItem.product))
        .filter(Order.id == order_id)
        .first()
    )
    if o is None:
        raise HTTPException(status_code=404, detail="Order not found")
    items = [
        OrderItemOut(
            id=it.id,
            product_id=it.product_id,
            product_sku=(it.product.sku if it.product else None),
            product_name=(it.product.name if it.product else None),
            quantity=it.quantity,
            unit_price=it.unit_price,
            line_total=round(it.quantity * it.unit_price, 2),
        )
        for it in (o.items or [])
    ]
    return OrderOut(
        id=o.id,
        order_number=o.order_number,
        status=o.status,
        total_amount=o.total_amount,
        currency=o.currency,
        shipping_address=o.shipping_address,
        tracking_number=o.tracking_number,
        placed_at=o.placed_at,
        shipped_at=o.shipped_at,
        delivered_at=o.delivered_at,
        notes=o.notes,
        customer_id=o.customer_id,
        customer_name=(o.customer.name if o.customer else None),
        customer_email=(o.customer.email if o.customer else None),
        items=items,
    )


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> OrderOut:
    o = db.get(Order, order_id)
    if o is None:
        raise HTTPException(status_code=404, detail="Order not found")

    o.status = payload.status
    if payload.tracking_number is not None:
        o.tracking_number = payload.tracking_number
    if payload.notes is not None:
        o.notes = payload.notes
    now = datetime.utcnow()
    if payload.status == OrderStatus.SHIPPED and not o.shipped_at:
        o.shipped_at = now
    if payload.status == OrderStatus.DELIVERED and not o.delivered_at:
        o.delivered_at = now

    db.commit()
    db.refresh(o)
    return get_order(o.id, db, _admin)  # type: ignore[arg-type]
