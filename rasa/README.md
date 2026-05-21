# Rasa NLU for Nova Desk

This directory contains the Rasa Open Source project that powers the
intent-classification stage of Nova Desk's LangGraph pipeline.

The FastAPI backend (`backend/services/rasa_client.py`) calls
`POST {RASA_SERVER_URL}/model/parse`. If Rasa is unreachable, the pipeline
falls back to LLM-based intent classification, so this service is **optional
but recommended for production** — it's free, fast, and runs locally without
sending traffic to OpenAI for every classification.

## Project layout

```
rasa/
├── config.yml           # NLU pipeline (DIET + fallback) and policies
├── domain.yml           # Intents, entities, slots, utter_ responses
├── credentials.yml      # Channel credentials (REST channel only by default)
├── endpoints.yml        # Action server + tracker store config
├── Dockerfile           # Containerized server, trains on build
└── data/
    ├── nlu.yml          # ~150 training examples across 20 intents
    ├── rules.yml        # Hard rules (greet/goodbye/escalate/fallback)
    └── stories.yml      # Multi-turn happy paths
```

## Local quick-start (without Docker)

```bash
python -m venv .venv-rasa
.venv-rasa\Scripts\Activate.ps1        # Windows PowerShell
# or: source .venv-rasa/bin/activate    # Linux/macOS

pip install "rasa==3.6.20"
cd rasa
rasa train --num-threads 4
rasa run --enable-api --cors "*" --port 5005
```

Then in `support_chatbot/.env` set:

```
RASA_SERVER_URL=http://localhost:5005
```

Restart the FastAPI backend. The chatbot will now prefer Rasa for intent
classification and use the LLM only when Rasa returns no intent or scores
below `FallbackClassifier.threshold` (0.55).

## Docker quick-start

```bash
docker build -t nova-rasa rasa
docker run --rm -p 5005:5005 nova-rasa
```

Or via the project's `docker-compose.yml`, the `rasa` service is already
wired in:

```bash
docker compose up rasa
```

## Smoke test

```bash
curl -X POST http://localhost:5005/model/parse \
     -H "Content-Type: application/json" \
     -d '{"text": "where is my order 12345?"}'
```

You should see a JSON body with `intent.name = "order_status"`,
`intent.confidence > 0.8`, and an extracted entity `{ "entity": "order_id",
"value": "12345" }`.

## Adding intents

1. Add 5+ examples to `data/nlu.yml` under a new `- intent:` block.
2. Register the intent name in `domain.yml` under `intents:`.
3. Optionally add a hard rule in `data/rules.yml` or a multi-turn story in
   `data/stories.yml`.
4. Re-train:

   ```bash
   rasa train --num-threads 4
   ```

5. Reload the running server: `rasa run` watches the `models/` directory and
   picks up new models automatically when called with `--enable-api`.

## How this plugs into the LangGraph pipeline

```
input_processing  →  intent_detection  →  knowledge_retrieval  →  llm_response  →  escalate  →  memory
                          │
                          ├── 1) Rasa /model/parse           (this service)
                          └── 2) LLM JSON classifier         (fallback, in services/llm.py)
```

`intent_detection.py` prefers Rasa when available (set
`RASA_SERVER_URL`) and only falls back to the LLM if Rasa returns nothing
or errors out. **Existing logic is fully preserved** — toggling Rasa on/off
is just an env var.
