# Nova Desk — AI-Powered Customer Support Platform

> **Your AI helpdesk, on call 24/7.**

A scalable, multi-channel AI customer-support platform. The MVP ships a web
chat experience plus a full admin panel; the same backend can later be plugged
into mobile / messaging channels without changing the workflow engine.

> **Embedding policy.** This project deliberately uses **OpenAI embeddings only**
> (`text-embedding-3-small` by default). Hugging Face Transformers and
> `sentence-transformers` are **not** dependencies and are not used anywhere.

## Stack

| Layer            | Tech                                                               |
| ---------------- | ------------------------------------------------------------------ |
| Backend          | Python 3.11, FastAPI, SQLAlchemy 2, WebSockets                     |
| Workflow         | LangGraph (one graph per chat turn)                                |
| LLM + embeddings | OpenAI (`gpt-4o-mini` and `text-embedding-3-small` by default)     |
| NLU (optional)   | Rasa Open Source — auto-fallback to LLM intent classification      |
| Vector store     | ChromaDB                                                           |
| Relational store | PostgreSQL (SQLite for local dev)                                  |
| Cache / queue    | Redis (with in-memory fallback)                                    |
| Frontend         | Flask + Jinja2 + Tailwind (CDN) — no Node toolchain                |
| Auth             | JWT access + refresh, role-based access control                    |
| Secrets at rest  | Fernet-encrypted external API keys (admin-managed)                 |
| Deployment       | Docker + Docker Compose + nginx                                    |

## Folder layout

```
support_chatbot/
├── backend/
│   ├── app/                # FastAPI entrypoint, config, deps, logger
│   ├── routes/             # auth · chat · documents · intents · users · api_keys · analytics · agent
│   ├── services/           # llm · embeddings · document_ingest/loaders · conversations · analytics · ...
│   ├── graphflow/          # LangGraph workflow (state, graph, nodes/)
│   ├── vectorstore/        # ChromaDB wrapper (OpenAI-only embeddings)
│   ├── database/           # SQLAlchemy base + bootstrap (creates default admin)
│   ├── models/             # ORM models
│   ├── schemas/            # Pydantic v2 schemas
│   ├── security/           # JWT, password hashing, Fernet encryption, RBAC
│   ├── tests/              # smoke tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/               # Flask + Jinja2 (server-rendered, proxies to backend)
│   ├── app.py              # Flask entry point
│   ├── api_client.py       # server-side requests client (JWT in Flask session)
│   ├── routes/             # auth · chat · admin blueprints
│   ├── templates/          # base · login · chat · admin/*.html (Nova Desk branded)
│   └── static/             # style.css, app.js, chat.js
├── rasa/                   # Rasa NLU project (config, domain, nlu, stories, Dockerfile)
├── docker/                 # nginx.conf, postgres init
├── docs/                   # architecture · api · deployment
├── docker-compose.yml
├── .env.example
└── README.md
```

## Quick start

### 1. Configure secrets

```bash
cp .env.example .env
```

Then set, at minimum:

```dotenv
OPENAI_API_KEY=sk-...
JWT_SECRET=<long random string>
APP_ENCRYPTION_KEY=<run: python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())">
```

### 2. Run with Docker Compose

```bash
docker compose up --build
```

| Service       | Port    | URL                                |
| ------------- | ------- | ---------------------------------- |
| nginx (proxy) | 80      | http://localhost                   |
| Frontend      | 5173    | http://localhost:5173              |
| Backend API   | 8000    | http://localhost:8000/docs         |
| Rasa NLU      | 5005    | http://localhost:5005              |
| PostgreSQL    | 5432    | —                                  |
| Redis         | 6379    | —                                  |
| ChromaDB      | 8001    | http://localhost:8001              |

Default admin: `admin@example.com / admin123` — **change after first login.**

### 3. Run without Docker (dev only)

**Backend** (one terminal):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate           # Windows PowerShell
# source .venv/bin/activate      # macOS / Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend** (a second terminal):

```bash
cd frontend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:BACKEND_URL = "http://localhost:8000"      # PowerShell
# export BACKEND_URL=http://localhost:8000       # bash/zsh
python -m flask --app app run --host 0.0.0.0 --port 5173 --debug
```

SQLite + embedded ChromaDB are used automatically when no `DATABASE_URL` /
`CHROMA_HOST` are set, so you can develop both services without Postgres or
Redis on your machine.

## Feature checklist

- ✅ Real-time chat (REST + WebSocket) with persistent transcripts
- ✅ Conversation sidebar — list, search, switch, delete, rename, **New chat** allocates a fresh `session_id`
- ✅ Document upload & ingestion: PDF, DOCX, TXT, MD, CSV, XLSX (+ optional OCR)
- ✅ RAG with OpenAI embeddings + ChromaDB
- ✅ Multi-turn conversation memory
- ✅ Intent classification — **Rasa Open Source project shipped** in `rasa/` (20 intents, 150+ examples) with LLM fallback
- ✅ Live-agent handover queue (Redis-backed) + agent reply endpoints
- ✅ Admin panel: documents, intents, users, API keys, analytics
- ✅ JWT auth + RBAC (`admin` / `agent` / `user`)
- ✅ Encrypted external API keys (Fernet)
- ✅ Smoke tests for the core endpoints
- ✅ Production-grade UI — Inter font, Lucide icons, dark-mode toggle, brand gradient, Nova logo, keyboard shortcuts (`Ctrl+Shift+O` = new chat, `Enter` = send, `Shift+Enter` = newline)
- 🟡 Mobile (React Native) — not in this scaffold; the backend is channel-agnostic
- 🟡 Streaming token-by-token responses — current bot reply is one chunk

## Workflow at a glance

```
input ─► intent ─► retrieve ─► respond ─► escalate ─► memory ─► END
```

See `docs/architecture.md` for the full breakdown.

## Tests

```bash
cd backend
pytest -q
```

The smoke tests don't require OpenAI/Chroma — they cover health, auth, and
empty history. The full chat turn (which calls OpenAI) is intentionally not
included in the smoke suite.

## Security notes

- The default admin credentials exist for first-run convenience. Change them.
- `APP_ENCRYPTION_KEY` must remain stable — rotating it invalidates every
  encrypted external API key in the DB.
- CORS origins are restricted to `APP_CORS_ORIGINS`.
- All admin/agent routes require a JWT with the appropriate role claim.
