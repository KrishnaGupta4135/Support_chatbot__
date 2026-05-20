"""SQLAlchemy engine + session + declarative base."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

_settings = get_settings()

_connect_args: dict = {}
_database_url = _settings.database_url

if _database_url.startswith("sqlite") and "///" in _database_url:
    _connect_args = {"check_same_thread": False}
    rel = _database_url.split("///", 1)[1]
    target = Path(rel)
    if not target.is_absolute():
        from app.config import PROJECT_ROOT

        target = (PROJECT_ROOT / target).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Rewrite the URL so SQLite uses the resolved absolute path instead of
    # treating it as relative to the current working directory.
    _database_url = f"sqlite:///{target.as_posix()}"

engine = create_engine(
    _database_url,
    connect_args=_connect_args,
    pool_pre_ping=True,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Project-wide declarative base."""
