# Rasa Open Source (optional)

The backend talks to a Rasa server at `RASA_SERVER_URL` (e.g. `http://rasa:5005`)
using the official `POST /model/parse` endpoint. If the variable is empty or the
server is unreachable, the LangGraph workflow transparently falls back to
LLM-based intent classification — Rasa is **never required**.

## Recommended layout

When you do want Rasa, drop a standard project in this folder:

```
backend/rasa/
├── config.yml
├── domain.yml
├── data/
│   ├── nlu.yml
│   ├── stories.yml
│   └── rules.yml
├── endpoints.yml
└── credentials.yml
```

## Train + run with Docker

Uncomment the `rasa` service in the root `docker-compose.yml` and run:

```bash
docker compose run --rm rasa train
docker compose up rasa
```

Then set `RASA_SERVER_URL=http://rasa:5005` in `.env` and restart the backend.

## Why a thin client?

We deliberately kept the integration to a single HTTP call (`services/rasa_client.py`)
so you can swap Rasa with any other intent engine (Snips, Wit.ai, your own model)
without touching the LangGraph workflow.
