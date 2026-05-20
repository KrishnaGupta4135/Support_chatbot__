"""Aggregations for the admin analytics dashboard."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import List

from sqlalchemy import func
from sqlalchemy.orm import Session

from models.conversation import Conversation, ConversationStatus
from models.feedback import Feedback
from models.message import Message, MessageSender
from schemas.analytics import AnalyticsCounter, AnalyticsOverview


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
