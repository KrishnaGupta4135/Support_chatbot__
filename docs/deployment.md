# Deployment

## Local — Docker Compose (recommended)

```bash
cp .env.example .env        # then fill in OPENAI_API_KEY + APP_ENCRYPTION_KEY + JWT_SECRET
docker compose up --build   # backend, frontend, postgres, redis, chromadb, nginx
```

Open:

- App + admin: http://localhost (proxied through nginx)
- Backend API docs: http://localhost:8000/docs
- Frontend dev server: http://localhost:5173

Default admin: `admin@example.com / admin123` — **change immediately**.

## Local — manual

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

SQLite is used by default, so you can run without Postgres or Redis. ChromaDB
falls back to embedded mode (`./data/chroma`).

## Cloud (AWS / Azure / DigitalOcean)

The repo is container-first; any host that runs Docker Compose works. For a
managed setup we recommend:

| Concern              | Suggestion                                           |
| -------------------- | ---------------------------------------------------- |
| Compute              | A single VM (t3.medium / Standard_B2s) for the MVP.  |
| Persistence          | Managed Postgres (RDS / Azure Database).             |
| Cache                | Managed Redis (Elasticache / Azure Cache).           |
| Vector DB            | Run ChromaDB as a sidecar; or migrate to pgvector.   |
| Static frontend      | Build with `npm run build` and serve via nginx / S3. |
| TLS                  | Caddy or `certbot` in front of nginx.                |

## CI/CD

`.github/workflows/` is intentionally not included in this scaffold — you'll
likely want to wire CI/CD to your own registry. A minimal GitHub Actions
pipeline should:

1. Run `pytest -q` against `backend/`.
2. Build the backend + frontend Docker images.
3. Push to your registry.
4. SSH or use `docker compose pull && up -d` on the host.
