"""Database bootstrap utilities."""

from __future__ import annotations

from app.logger import get_logger
from database.base import Base, SessionLocal, engine

# Import every model module so SQLAlchemy registers their tables.
from models import (  # noqa: F401
    api_key,
    commerce,
    conversation,
    document,
    feedback,
    intent,
    message,
    user,
)
from models.user import User, UserRole
from security.passwords import hash_password

logger = get_logger("database")


def init_db() -> None:
    """Create tables that don't exist yet."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database schema ensured.")


def ensure_default_admin() -> None:
    """If no admin exists, create one with credentials admin@example.com / admin123."""
    with SessionLocal() as db:
        existing = db.query(User).filter(User.role == UserRole.ADMIN).first()
        if existing is not None:
            return
        admin = User(
            name="Default Admin",
            email="admin@example.com",
            password_hash=hash_password("admin123"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        logger.warning(
            "Created default admin admin@example.com / admin123 — CHANGE THIS PASSWORD."
        )


def ensure_seed_data() -> None:
    """Populate dummy commerce data on first run (idempotent)."""
    from database.seed_data import seed_commerce_data

    with SessionLocal() as db:
        try:
            result = seed_commerce_data(db)
            if not result.get("skipped"):
                logger.info("Seeded commerce data: %s", result)
        except Exception as exc:  # noqa: BLE001
            # Never block startup on seeding — log and move on.
            logger.exception("Commerce seeding failed: %s", exc)
