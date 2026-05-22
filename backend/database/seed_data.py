"""Seed dummy commerce data on first run.

The bot is more useful when it has something concrete to answer about, so on
startup we check whether the commerce tables are empty and, if so, drop in
6 customers, 12 products, and ~20 orders. We then index a one-paragraph
summary of each order into ChromaDB so RAG can answer questions like
*"where is order N-1003?"* without any tools/function-calls.

Re-running is a no-op: the function bails out early if any orders exist.
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta
from typing import List, Tuple

from sqlalchemy.orm import Session

from app.logger import get_logger
from models.commerce import Customer, Order, OrderItem, OrderStatus, Product
from services.embeddings import embed_texts
from vectorstore.chroma import upsert_chunks

logger = get_logger("database.seed")


# ─────────────────── source data ───────────────────

CUSTOMERS: List[dict] = [
    {"name": "Alex Rivera",     "email": "alex.rivera@example.com",   "phone": "+1-415-555-0142", "country": "USA"},
    {"name": "Priya Shah",      "email": "priya.shah@example.com",    "phone": "+91-80-555-0117", "country": "India"},
    {"name": "Linus Berg",      "email": "linus.berg@example.com",    "phone": "+46-8-555-0188",  "country": "Sweden"},
    {"name": "Mariana Costa",   "email": "mariana.costa@example.com", "phone": "+55-11-555-0144", "country": "Brazil"},
    {"name": "Hiro Tanaka",     "email": "hiro.tanaka@example.com",   "phone": "+81-3-555-0191",  "country": "Japan"},
    {"name": "Elena Petrov",    "email": "elena.petrov@example.com",  "phone": "+49-30-555-0156", "country": "Germany"},
]

PRODUCTS: List[dict] = [
    {"sku": "ND-MUG-01",   "name": "Nova Insulated Mug",        "category": "Drinkware",   "price":  18.00, "stock": 240, "description": "12oz double-wall stainless mug; keeps coffee hot 6h."},
    {"sku": "ND-TEE-BLK",  "name": "Nova Logo Tee — Black",     "category": "Apparel",     "price":  24.00, "stock": 530, "description": "100% combed cotton, fitted unisex cut."},
    {"sku": "ND-TEE-WHT",  "name": "Nova Logo Tee — White",     "category": "Apparel",     "price":  24.00, "stock": 410, "description": "100% combed cotton, fitted unisex cut."},
    {"sku": "ND-HOOD-01",  "name": "Nova Pullover Hoodie",      "category": "Apparel",     "price":  62.00, "stock":  90, "description": "Heavyweight 380gsm fleece, kangaroo pocket."},
    {"sku": "ND-CAP-01",   "name": "Nova Six-Panel Cap",        "category": "Accessories", "price":  19.00, "stock": 180, "description": "Adjustable strap, embroidered crest."},
    {"sku": "ND-STK-PCK",  "name": "Sticker Pack (10)",         "category": "Accessories", "price":   8.00, "stock": 999, "description": "Vinyl, dishwasher-safe, 10 designs."},
    {"sku": "ND-NOTE-A5",  "name": "Notebook A5 — Dotted",      "category": "Stationery",  "price":  14.00, "stock": 320, "description": "120gsm fountain-pen friendly paper, 192 pages."},
    {"sku": "ND-PEN-G07",  "name": "Gel Pen 0.7mm",             "category": "Stationery",  "price":   4.00, "stock": 800, "description": "Smudge-free, refillable, black ink."},
    {"sku": "ND-BOOK-AI",  "name": "Field Guide to AI Support", "category": "Books",       "price":  29.00, "stock":  60, "description": "184-page paperback, examples & playbooks."},
    {"sku": "ND-LIC-PRO",  "name": "Nova Pro License — 1yr",    "category": "Software",    "price": 199.00, "stock": 999, "description": "Single-seat annual subscription. Email-delivered."},
    {"sku": "ND-LIC-TEAM", "name": "Nova Team License — 1yr",   "category": "Software",    "price": 599.00, "stock": 999, "description": "Up to 5 seats, annual. Priority support."},
    {"sku": "ND-GIFT-50",  "name": "Gift Card $50",             "category": "Gift Cards",  "price":  50.00, "stock": 999, "description": "Email-delivered, no expiry."},
]


# ─────────────────── helpers ───────────────────

def _make_order_number() -> str:
    return "N-" + str(random.randint(1000, 9999))


def _build_order(
    customer: Customer,
    products: List[Product],
    *,
    days_ago: int,
    status: OrderStatus,
) -> Tuple[Order, List[OrderItem]]:
    chosen = random.sample(products, k=random.randint(1, 3))
    placed_at = datetime.utcnow() - timedelta(days=days_ago)

    items: List[OrderItem] = []
    total = 0.0
    for p in chosen:
        qty = random.randint(1, 3)
        unit_price = float(p.price)
        items.append(
            OrderItem(product_id=p.id, quantity=qty, unit_price=unit_price)
        )
        total += qty * unit_price

    order = Order(
        order_number=_make_order_number(),
        customer_id=customer.id,
        status=status,
        total_amount=round(total, 2),
        currency="USD",
        shipping_address=f"{random.randint(1, 999)} Main St, {customer.country}",
        tracking_number=("TRK" + uuid.uuid4().hex[:10].upper()) if status in (OrderStatus.SHIPPED, OrderStatus.DELIVERED) else None,
        placed_at=placed_at,
        shipped_at=placed_at + timedelta(days=1) if status in (OrderStatus.SHIPPED, OrderStatus.DELIVERED) else None,
        delivered_at=placed_at + timedelta(days=4) if status == OrderStatus.DELIVERED else None,
        notes=None,
    )
    return order, items


def _order_summary_text(order: Order, customer: Customer, items_with_products: List[Tuple[OrderItem, Product]]) -> str:
    """Plain-text summary used both for ChromaDB indexing and any future tool calls."""
    line_items = "\n".join(
        f"  - {p.name} (SKU {p.sku}) × {it.quantity} @ ${it.unit_price:.2f}"
        for it, p in items_with_products
    )
    parts = [
        f"Order {order.order_number}",
        f"Status: {order.status.value}",
        f"Customer: {customer.name} <{customer.email}>",
        f"Placed: {order.placed_at:%Y-%m-%d}",
        f"Total: ${order.total_amount:.2f} {order.currency}",
        f"Shipping address: {order.shipping_address or '—'}",
    ]
    if order.tracking_number:
        parts.append(f"Tracking: {order.tracking_number}")
    if order.shipped_at:
        parts.append(f"Shipped: {order.shipped_at:%Y-%m-%d}")
    if order.delivered_at:
        parts.append(f"Delivered: {order.delivered_at:%Y-%m-%d}")
    parts.append("Items:")
    parts.append(line_items)
    return "\n".join(parts)


# ─────────────────── public entry point ───────────────────

def seed_commerce_data(db: Session, *, force: bool = False, index_to_chroma: bool = True) -> dict:
    """Populate dummy commerce data and (optionally) index it into ChromaDB.

    Returns a small dict so the caller can log what happened.
    """
    if not force and db.query(Order).first() is not None:
        logger.info("Commerce seed skipped — orders already exist.")
        return {"skipped": True}

    random.seed(42)  # deterministic seed for repeatability

    # 1. Customers
    customers: List[Customer] = []
    for c in CUSTOMERS:
        existing = db.query(Customer).filter(Customer.email == c["email"]).first()
        if existing:
            customers.append(existing)
            continue
        cust = Customer(**c)
        db.add(cust)
        customers.append(cust)
    db.commit()
    for c in customers:
        db.refresh(c)

    # 2. Products
    products: List[Product] = []
    for p in PRODUCTS:
        existing = db.query(Product).filter(Product.sku == p["sku"]).first()
        if existing:
            products.append(existing)
            continue
        prod = Product(**p)
        db.add(prod)
        products.append(prod)
    db.commit()
    for p in products:
        db.refresh(p)

    # 3. Orders — vary status and age so analytics has something to chew on
    plan: List[Tuple[int, OrderStatus]] = [
        (60, OrderStatus.DELIVERED), (45, OrderStatus.DELIVERED), (30, OrderStatus.DELIVERED),
        (20, OrderStatus.DELIVERED), (15, OrderStatus.DELIVERED), (10, OrderStatus.DELIVERED),
        (8,  OrderStatus.SHIPPED),   (6,  OrderStatus.SHIPPED),   (5, OrderStatus.SHIPPED),
        (4,  OrderStatus.PROCESSING), (3, OrderStatus.PROCESSING),
        (2,  OrderStatus.PAID),      (1,  OrderStatus.PAID),
        (1,  OrderStatus.PENDING),
        (40, OrderStatus.CANCELLED),
        (35, OrderStatus.REFUNDED),
        (12, OrderStatus.SHIPPED),
        (7,  OrderStatus.SHIPPED),
        (25, OrderStatus.DELIVERED),
        (50, OrderStatus.DELIVERED),
    ]

    created_orders: List[Tuple[Order, List[Tuple[OrderItem, Product]]]] = []
    for days_ago, status in plan:
        cust = random.choice(customers)
        order, items = _build_order(cust, products, days_ago=days_ago, status=status)
        db.add(order)
        db.flush()  # get order.id
        for it in items:
            it.order_id = order.id
            db.add(it)
        db.commit()
        db.refresh(order)
        items_with_products = [(it, db.get(Product, it.product_id)) for it in items]
        created_orders.append((order, items_with_products))

    logger.info(
        "Commerce seed: %d customers, %d products, %d orders.",
        len(customers), len(products), len(created_orders),
    )

    # 4. Index into ChromaDB so the bot can answer order/product questions.
    indexed = 0
    if index_to_chroma:
        try:
            texts: List[str] = []
            ids: List[str] = []
            metadatas: List[dict] = []
            for order, items_with_products in created_orders:
                cust = db.get(Customer, order.customer_id)
                summary = _order_summary_text(order, cust, items_with_products)
                texts.append(summary)
                ids.append(f"order-{order.id}-{uuid.uuid4().hex[:8]}")
                metadatas.append({
                    "kind": "order",
                    "order_number": order.order_number,
                    "customer_email": cust.email,
                    "status": order.status.value,
                    "filename": f"orders/{order.order_number}.txt",
                })
            for p in products:
                texts.append(
                    f"Product {p.name} (SKU {p.sku}, category {p.category}). "
                    f"Price ${float(p.price):.2f}. {p.description or ''}"
                )
                ids.append(f"product-{p.id}-{uuid.uuid4().hex[:8]}")
                metadatas.append({
                    "kind": "product",
                    "sku": p.sku,
                    "filename": f"products/{p.sku}.txt",
                })

            embeddings = embed_texts(texts, db=db)
            upsert_chunks(ids=ids, texts=texts, embeddings=embeddings, metadatas=metadatas)
            indexed = len(texts)
            logger.info("Indexed %d commerce summaries into ChromaDB.", indexed)
        except Exception as exc:  # noqa: BLE001
            # Don't fail startup if Chroma/OpenAI is unreachable — the data
            # is still in SQL and the next reindex will pick it up.
            logger.warning("Skipped Chroma indexing of commerce data: %s", exc)

    return {
        "skipped": False,
        "customers": len(customers),
        "products": len(products),
        "orders": len(created_orders),
        "indexed": indexed,
    }
