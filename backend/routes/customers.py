"""Customer CRUD for the admin panel.

All endpoints require admin role. List view returns lightweight rows
augmented with denormalised order counters (LTV, last order date).
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.deps import get_db, require_admin
from models.commerce import Customer, Order
from models.user import User
from schemas.commerce import (
    CustomerCreate,
    CustomerOut,
    CustomerUpdate,
    CustomerWithStats,
    OrderListItem,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# List + search
# ---------------------------------------------------------------------------
@router.get("", response_model=List[CustomerWithStats])
def list_customers(
    q: Optional[str] = Query(default=None, max_length=255, description="Substring match on name/email"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> List[CustomerWithStats]:
    # Aggregate orders so a single round-trip yields LTV + last order ts.
    agg = (
        db.query(
            Order.customer_id.label("cid"),
            func.count(Order.id).label("order_count"),
            func.coalesce(func.sum(Order.total_amount), 0.0).label("ltv"),
            func.max(Order.placed_at).label("last_order_at"),
        )
        .group_by(Order.customer_id)
        .subquery()
    )

    qry = (
        db.query(
            Customer,
            func.coalesce(agg.c.order_count, 0).label("order_count"),
            func.coalesce(agg.c.ltv, 0.0).label("lifetime_value"),
            agg.c.last_order_at.label("last_order_at"),
        )
        .outerjoin(agg, agg.c.cid == Customer.id)
    )
    if q:
        needle = f"%{q.lower()}%"
        qry = qry.filter(
            or_(func.lower(Customer.name).like(needle), func.lower(Customer.email).like(needle))
        )

    qry = qry.order_by(desc(Customer.created_at)).offset(offset).limit(limit)

    out: List[CustomerWithStats] = []
    for cust, oc, ltv, last_ts in qry.all():
        out.append(
            CustomerWithStats(
                id=cust.id,
                name=cust.name,
                email=cust.email,
                phone=cust.phone,
                country=cust.country,
                created_at=cust.created_at,
                order_count=int(oc or 0),
                lifetime_value=float(ltv or 0.0),
                last_order_at=last_ts,
            )
        )
    return out


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------
@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> CustomerOut:
    existing = db.query(Customer).filter(Customer.email == payload.email).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Customer with email {payload.email} already exists")

    cust = Customer(
        name=payload.name.strip(),
        email=payload.email.strip().lower(),
        phone=(payload.phone or None),
        country=(payload.country or None),
        created_at=datetime.utcnow(),
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return CustomerOut.model_validate(cust)


# ---------------------------------------------------------------------------
# Detail + orders
# ---------------------------------------------------------------------------
@router.get("/{customer_id}", response_model=CustomerWithStats)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> CustomerWithStats:
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    stats = (
        db.query(
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_amount), 0.0),
            func.max(Order.placed_at),
        )
        .filter(Order.customer_id == customer_id)
        .first()
    )
    oc, ltv, last_ts = stats or (0, 0.0, None)
    return CustomerWithStats(
        id=cust.id,
        name=cust.name,
        email=cust.email,
        phone=cust.phone,
        country=cust.country,
        created_at=cust.created_at,
        order_count=int(oc or 0),
        lifetime_value=float(ltv or 0.0),
        last_order_at=last_ts,
    )


@router.get("/{customer_id}/orders", response_model=List[OrderListItem])
def list_customer_orders(
    customer_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> List[OrderListItem]:
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    rows = (
        db.query(Order)
        .filter(Order.customer_id == customer_id)
        .order_by(desc(Order.placed_at))
        .all()
    )
    return [
        OrderListItem(
            id=o.id,
            order_number=o.order_number,
            status=o.status,
            total_amount=o.total_amount,
            currency=o.currency,
            placed_at=o.placed_at,
            customer_id=o.customer_id,
            customer_name=cust.name,
            customer_email=cust.email,
            item_count=len(o.items or []),
        )
        for o in rows
    ]


# ---------------------------------------------------------------------------
# Update + delete
# ---------------------------------------------------------------------------
@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> CustomerOut:
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    data = payload.model_dump(exclude_unset=True)
    if "email" in data and data["email"]:
        existing = (
            db.query(Customer)
            .filter(Customer.email == data["email"], Customer.id != customer_id)
            .first()
        )
        if existing is not None:
            raise HTTPException(status_code=409, detail="Another customer already uses that email")
        cust.email = data["email"].strip().lower()
    if "name" in data and data["name"]:
        cust.name = data["name"].strip()
    if "phone" in data:
        cust.phone = data["phone"] or None
    if "country" in data:
        cust.country = data["country"] or None

    db.commit()
    db.refresh(cust)
    return CustomerOut.model_validate(cust)


@router.delete("/{customer_id}", status_code=204)
def delete_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    cust = db.get(Customer, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    db.delete(cust)
    db.commit()
    return None
