"""Aggregations for the admin analytics dashboard."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Dict, List

from sqlalchemy import func
from sqlalchemy.orm import Session

from models.commerce import Customer, Order, OrderItem, OrderStatus, Product
from models.conversation import Conversation, ConversationStatus
from models.feedback import Feedback
from models.message import Message, MessageSender
from schemas.analytics import (
    AnalyticsCounter,
    AnalyticsOverview,
    CommerceOverview,
    TimeBucket,
)


def overview(db: Session, days: int = 7) -> AnalyticsOverview:
    since = datetime.utcnow() - timedelta(days=days)

    total_conversations = db.query(func.count(Conversation.id)).scalar() or 0
    total_messages = db.query(func.count(Message.id)).scalar() or 0

    avg_resp = (
        db.query(func.avg(Message.response_time_ms))
        .filter(Message.sender_type == MessageSender.BOT)
        .filter(Message.response_time_ms.isnot(None))
        .scalar()
        or 0.0
    )

    helpful = db.query(func.count(Feedback.id)).filter(Feedback.score == 1).scalar() or 0
    not_helpful = db.query(func.count(Feedback.id)).filter(Feedback.score == -1).scalar() or 0

    escalated = (
        db.query(func.count(Conversation.id))
        .filter(
            Conversation.status.in_(
                [ConversationStatus.ESCALATED, ConversationStatus.HANDLED_BY_AGENT]
            )
        )
        .scalar()
        or 0
    )
    escalation_rate = (escalated / total_conversations) if total_conversations else 0.0

    daily_active_users = (
        db.query(func.count(func.distinct(Conversation.user_id)))
        .filter(Conversation.user_id.isnot(None))
        .filter(Conversation.updated_at >= since)
        .scalar()
        or 0
    )

    top_intents_rows = (
        db.query(Message.intent, func.count(Message.id))
        .filter(Message.sender_type == MessageSender.BOT)
        .filter(Message.intent.isnot(None))
        .group_by(Message.intent)
        .order_by(func.count(Message.id).desc())
        .limit(10)
        .all()
    )
    top_intents: List[AnalyticsCounter] = [
        AnalyticsCounter(label=name or "unknown", value=float(count))
        for name, count in top_intents_rows
    ]

    # "Unanswered" = messages where the bot escalated or admitted no answer.
    top_unanswered_rows = (
        db.query(Message.content, func.count(Message.id))
        .filter(Message.sender_type == MessageSender.USER)
        .filter(
            Message.conversation_id.in_(
                db.query(Conversation.id).filter(
                    Conversation.status == ConversationStatus.ESCALATED
                )
            )
        )
        .group_by(Message.content)
        .order_by(func.count(Message.id).desc())
        .limit(10)
        .all()
    )
    top_unanswered: List[AnalyticsCounter] = [
        AnalyticsCounter(label=(text or "")[:120], value=float(count))
        for text, count in top_unanswered_rows
    ]

    return AnalyticsOverview(
        total_conversations=int(total_conversations),
        total_messages=int(total_messages),
        avg_response_time_ms=float(avg_resp or 0.0),
        feedback_helpful=int(helpful),
        feedback_not_helpful=int(not_helpful),
        escalation_rate=float(escalation_rate),
        daily_active_users=int(daily_active_users),
        top_intents=top_intents,
        top_unanswered=top_unanswered,
    )


# ---------------------------------------------------------------------------
# Commerce dashboard
# ---------------------------------------------------------------------------
def _fill_daily_series(
    rows: List[tuple], days: int, *, value_idx: int = 1, count_idx: int | None = None
) -> List[TimeBucket]:
    """Turn a list of (date, value[, count]) tuples into a dense per-day series.

    Missing days are filled with zeros so the chart renders smoothly.
    """
    today = date.today()
    start = today - timedelta(days=days - 1)

    by_date: Dict[str, tuple[float, int]] = {}
    for r in rows:
        # date col may come back as datetime or date depending on dialect
        raw = r[0]
        if isinstance(raw, datetime):
            d = raw.date()
        elif isinstance(raw, date):
            d = raw
        else:
            # SQLite returns strings for func.date()
            try:
                d = datetime.fromisoformat(str(raw)).date()
            except Exception:
                continue
        key = d.isoformat()
        v = float(r[value_idx] or 0.0)
        c = int(r[count_idx] or 0) if count_idx is not None else 0
        prev_v, prev_c = by_date.get(key, (0.0, 0))
        by_date[key] = (prev_v + v, prev_c + c)

    series: List[TimeBucket] = []
    for offset in range(days):
        d = start + timedelta(days=offset)
        key = d.isoformat()
        v, c = by_date.get(key, (0.0, 0))
        series.append(TimeBucket(date=key, value=round(v, 2), count=c))
    return series


def commerce_overview(db: Session, days: int = 30) -> CommerceOverview:
    since = datetime.utcnow() - timedelta(days=days)
    thirty = datetime.utcnow() - timedelta(days=30)

    total_customers = db.query(func.count(Customer.id)).scalar() or 0
    total_orders = db.query(func.count(Order.id)).scalar() or 0
    total_revenue = float(db.query(func.coalesce(func.sum(Order.total_amount), 0.0)).scalar() or 0.0)

    open_statuses = (OrderStatus.PENDING, OrderStatus.PROCESSING, OrderStatus.PAID)
    open_orders = (
        db.query(func.count(Order.id)).filter(Order.status.in_(open_statuses)).scalar() or 0
    )
    in_transit = (
        db.query(func.count(Order.id)).filter(Order.status == OrderStatus.SHIPPED).scalar() or 0
    )
    delivered_last_30d = (
        db.query(func.count(Order.id))
        .filter(Order.status == OrderStatus.DELIVERED)
        .filter(Order.delivered_at.isnot(None))
        .filter(Order.delivered_at >= thirty)
        .scalar()
        or 0
    )

    status_rows = (
        db.query(Order.status, func.count(Order.id), func.coalesce(func.sum(Order.total_amount), 0.0))
        .group_by(Order.status)
        .all()
    )
    orders_by_status = [
        AnalyticsCounter(label=str(s.value if hasattr(s, "value") else s), value=float(c or 0))
        for s, c, _ in status_rows
    ]
    revenue_by_status = [
        AnalyticsCounter(label=str(s.value if hasattr(s, "value") else s), value=float(rev or 0.0))
        for s, _, rev in status_rows
    ]

    sales_rows = (
        db.query(
            func.date(Order.placed_at).label("d"),
            func.coalesce(func.sum(Order.total_amount), 0.0),
            func.count(Order.id),
        )
        .filter(Order.placed_at >= since)
        .group_by(func.date(Order.placed_at))
        .all()
    )
    sales_over_time = _fill_daily_series(sales_rows, days=days, value_idx=1, count_idx=2)

    cust_rows = (
        db.query(func.date(Customer.created_at).label("d"), func.count(Customer.id))
        .filter(Customer.created_at >= since)
        .group_by(func.date(Customer.created_at))
        .all()
    )
    # squeeze into the same shape — value=count, count=count
    cust_tuples = [(d, c, c) for d, c in cust_rows]
    new_customers_over_time = _fill_daily_series(cust_tuples, days=days, value_idx=1, count_idx=2)

    top_qty_rows = (
        db.query(Product.name, func.sum(OrderItem.quantity))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .group_by(Product.name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(8)
        .all()
    )
    top_products = [
        AnalyticsCounter(label=name or "(unnamed)", value=float(qty or 0))
        for name, qty in top_qty_rows
    ]

    top_rev_rows = (
        db.query(Product.name, func.sum(OrderItem.quantity * OrderItem.unit_price))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .group_by(Product.name)
        .order_by(func.sum(OrderItem.quantity * OrderItem.unit_price).desc())
        .limit(8)
        .all()
    )
    top_revenue_products = [
        AnalyticsCounter(label=name or "(unnamed)", value=float(rev or 0.0))
        for name, rev in top_rev_rows
    ]

    country_rows = (
        db.query(Customer.country, func.count(Customer.id))
        .filter(Customer.country.isnot(None))
        .group_by(Customer.country)
        .order_by(func.count(Customer.id).desc())
        .limit(8)
        .all()
    )
    top_countries = [
        AnalyticsCounter(label=ctry or "Unknown", value=float(c or 0))
        for ctry, c in country_rows
    ]

    return CommerceOverview(
        total_customers=int(total_customers),
        total_orders=int(total_orders),
        total_revenue=float(total_revenue),
        open_orders=int(open_orders),
        in_transit=int(in_transit),
        delivered_last_30d=int(delivered_last_30d),
        orders_by_status=orders_by_status,
        revenue_by_status=revenue_by_status,
        sales_over_time=sales_over_time,
        new_customers_over_time=new_customers_over_time,
        top_products=top_products,
        top_revenue_products=top_revenue_products,
        top_countries=top_countries,
    )
