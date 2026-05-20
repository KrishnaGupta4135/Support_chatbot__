# Architecture

## High-level picture

```
┌────────────────┐        ┌──────────────────────────────┐       ┌─────────────┐
│   Frontend     │  HTTPS │       FastAPI Backend        │ embed │   OpenAI    │
│ (React + Vite) │ ─────▶ │ ┌──────────────────────────┐ │  ────▶│  (LLM +     │
│                │ ◀───── │ │      LangGraph chat      │ │       │  embeddings)│
└────────────────┘  WS    │ │       workflow           │ │       └─────────────┘
                          │ └──────────────────────────┘ │
                          │   │      │       │       │   │
                          │   ▼      ▼       ▼       ▼   │
                          │ Postgres Redis  Chroma  Rasa │
                          └──────────────────────────────┘
                                                 (optional)
```

## Components

| Component              | Technology              | Purpose                                          |
| ---------------------- | ----------------------- | ------------------------------------------------ |
| Frontend               | React + Vite + TS + Tailwind | Chat UI, admin dashboard                    |
| Backend API            | FastAPI                 | REST + WebSocket, JWT auth, RBAC                 |
| Workflow orchestration | LangGraph               | One graph per chat turn (see below)              |
| LLM + embeddings       | OpenAI                  | gpt-4o-mini + text-embedding-3-small             |
| Intent engine          | Rasa Open Source (opt.) | Classical NLU; fallback is LLM JSON-mode         |
| Vector store           | ChromaDB                | RAG retrieval against ingested documents         |
| Relational store       | Postgres / SQLite       | Users, conversations, messages, intents, …       |
| Cache / queue          | Redis                   | Live-agent handover queue, future rate limiting  |
| Reverse proxy          | nginx                   | TLS termination, WebSocket upgrade               |

## LangGraph chat turn

```
input ──► intent ──► retrieve ──► respond ──► escalate ──► memory ──► END
  │
  └─(error)─────────────────────────────────────────────────► memory ──► END
```

Nodes live in `backend/graphflow/nodes/` and share a `ChatState` TypedDict. Each
node returns a partial state update; LangGraph merges them.

## Data flow for a single user message

1. Client sends `POST /api/chat/message` (or a WS frame).
2. `input_processing_node` sanitizes & language-tags the message.
3. `intent_detection_node` calls Rasa (if configured) else the LLM.
4. `knowledge_retrieval_node` embeds the message with OpenAI and queries Chroma.
5. `llm_response_node` builds a system prompt with retrieved chunks and any
   admin-defined response template, then calls OpenAI chat completions.
6. `human_escalation_node` enqueues the conversation if confidence is low or
   no relevant chunks were found.
7. `memory_node` persists user + bot messages and updates conversation status.

## Security

- Passwords: bcrypt via `passlib`.
- Auth: JWT (access + refresh) with role claims.
- API keys (admin-managed external secrets) are encrypted at rest with Fernet
  using `APP_ENCRYPTION_KEY`.
- CORS origins are configurable via `APP_CORS_ORIGINS`.
