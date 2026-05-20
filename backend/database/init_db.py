"""Database bootstrap utilities."""

from __future__ import annotations

from app.logger import get_logger
from database.base import Base, SessionLocal, engine

# Import every model module so SQLAlchemy registers their tables.
from models import api_key, conversation, document, feedback, intent, message, user  # noqa: F401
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
