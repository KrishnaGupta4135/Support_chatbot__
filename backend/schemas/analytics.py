from __future__ import annotations

from typing import List

from pydantic import BaseModel


class AnalyticsCounter(BaseModel):
    label: str
    value: float


class AnalyticsOverview(BaseModel):
    total_conversations: int
    total_messages: int
    avg_response_time_ms: float
    feedback_helpful: int
    feedback_not_helpful: int
    escalation_rate: float           # 0..1
    daily_active_users: int
    top_intents: List[AnalyticsCounter]
    top_unanswered: List[AnalyticsCounter]


class TimeBucket(BaseModel):
    """One row of a time-series chart."""

    date: str   # ISO date "YYYY-MM-DD"
    value: float
    count: int = 0


class CommerceOverview(BaseModel):
    """Aggregates over the commerce tables — feeds the admin dashboard charts."""

    total_customers: int
    total_orders: int
    total_revenue: float
    open_orders: int          # pending + processing
    in_transit: int           # shipped (not yet delivered)
    delivered_last_30d: int

    orders_by_status: List[AnalyticsCounter]   # status -> count
    revenue_by_status: List[AnalyticsCounter]  # status -> sum(total)
    sales_over_time: List[TimeBucket]          # daily revenue last N days
    new_customers_over_time: List[TimeBucket]
    top_products: List[AnalyticsCounter]       # name -> qty sold
    top_revenue_products: List[AnalyticsCounter]  # name -> revenue
    top_countries: List[AnalyticsCounter]

