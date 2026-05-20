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
