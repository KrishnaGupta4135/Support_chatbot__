"""Analytics dashboard data."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.deps import get_db, require_admin
from models.user import User
from schemas.analytics import AnalyticsOverview
from services.analytics import overview

router = APIRouter()


@router.get("/overview", response_model=AnalyticsOverview)
def get_overview(
    days: int = Query(default=7, ge=1, le=365),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AnalyticsOverview:
    return overview(db, days=days)
