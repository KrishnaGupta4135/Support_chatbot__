"""Pydantic schemas for commerce resources (customers, orders, products).

Used by the admin panel + future public APIs. Keep these small and explicit —
they're DTOs, not the SQLAlchemy models.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from models.commerce import OrderStatus


# ---------------------------------------------------------------------------
# Customer
# ---------------------------------------------------------------------------
class CustomerBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=40)
    country: Optional[str] = Field(default=None, max_length=64)


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=40)
    country: Optional[str] = Field(default=None, max_length=64)


class CustomerOut(CustomerBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class CustomerWithStats(CustomerOut):
    """Used in list views — includes denormalised counters."""

    order_count: int = 0
    lifetime_value: float = 0.0
    last_order_at: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Order
# ---------------------------------------------------------------------------
class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    product_sku: Optional[str] = None
    product_name: Optional[str] = None
    quantity: int
    unit_price: float
    line_total: float = 0.0


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    status: OrderStatus
    total_amount: float
    currency: str
    shipping_address: Optional[str] = None
    tracking_number: Optional[str] = None
    placed_at: datetime
    shipped_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    notes: Optional[str] = None
    customer_id: int
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    items: List[OrderItemOut] = []


class OrderListItem(BaseModel):
    """Lighter row for table views — omits items list."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    status: OrderStatus
    total_amount: float
    currency: str
    placed_at: datetime
    customer_id: int
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    item_count: int = 0


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    tracking_number: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Product (light view for the admin)
# ---------------------------------------------------------------------------
class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    category: Optional[str] = None
    price: float
    stock: int
