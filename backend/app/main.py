"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.logger import get_logger
from database.init_db import ensure_default_admin, ensure_seed_data, init_db
from routes import (
    agent,
    analytics,
    api_keys,
    auth,
    chat,
    customers,
    documents,
    intents,
    orders,
    users,
)

settings = get_settings()
logger = get_logger("app")

app = FastAPI(
    title="AI Customer Support Chatbot",
    version="0.1.0",
    description=(
        "Multi-channel AI customer support platform. LangGraph + ChromaDB + "
        "OpenAI embeddings, with optional Rasa intent engine and live-agent handover."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    logger.info("Starting up (env=%s, db=%s)", settings.app_env, settings.database_url.split("@")[-1])
    init_db()
    ensure_default_admin()
    ensure_seed_data()


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}


# Routers
app.include_router(auth.router,       prefix="/api/auth",        tags=["auth"])
app.include_router(chat.router,       prefix="/api/chat",        tags=["chat"])
app.include_router(documents.router,  prefix="/api/documents",   tags=["documents"])
app.include_router(intents.router,    prefix="/api/intents",     tags=["intents"])
app.include_router(users.router,      prefix="/api/users",       tags=["users"])
app.include_router(api_keys.router,   prefix="/api/api-keys",    tags=["api-keys"])
app.include_router(analytics.router,  prefix="/api/analytics",   tags=["analytics"])
app.include_router(agent.router,      prefix="/api/agent",       tags=["agent"])
app.include_router(customers.router,  prefix="/api/customers",   tags=["customers"])
app.include_router(orders.router,     prefix="/api/orders",      tags=["orders"])
