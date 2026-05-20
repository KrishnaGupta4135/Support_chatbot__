# API Reference (selected)

The full live OpenAPI is available at `http://localhost:8000/docs` once the
backend is running.

## Auth

| Method | Path                  | Body                              | Notes                       |
| ------ | --------------------- | --------------------------------- | --------------------------- |
| POST   | `/api/auth/register`  | `{name, email, password}`         | Creates a `user` role.      |
| POST   | `/api/auth/login`     | `{email, password}`               | Returns access + refresh.   |
| POST   | `/api/auth/refresh`   | `{refresh_token}`                 | Rotates the access token.   |
| GET    | `/api/auth/me`        | —                                 | Bearer token required.      |

## Chat

| Method | Path                                | Body                          | Notes                                                                 |
| ------ | ----------------------------------- | ----------------------------- | --------------------------------------------------------------------- |
| POST   | `/api/chat/message`                 | `{session_id, message}`       | Runs the LangGraph chat turn. Returns user + bot messages and sources.|
| GET    | `/api/chat/history/{session_id}`    | —                             | Full transcript.                                                      |
| POST   | `/api/chat/feedback/{message_id}`   | `{score: 1\|-1, comment?}`    | Stores user feedback on a bot message.                                |
| WS     | `/api/chat/ws/{session_id}?token=…` | `{"message": "..."}` per frame| Real-time chat. Bot reply is pushed back as JSON.                      |

## Documents

| Method | Path                          | Body / Query              | Notes                            |
| ------ | ----------------------------- | ------------------------- | -------------------------------- |
| POST   | `/api/documents`              | `multipart/form-data`     | Ingestion runs in the background.|
| GET    | `/api/documents`              | —                         | List with statuses.              |
| POST   | `/api/documents/{id}/reindex` | —                         | Admin-only.                      |
| POST   | `/api/documents/reindex-all`  | —                         | Admin-only. Slow.                |
| DELETE | `/api/documents/{id}`         | —                         | Admin-only. Cleans Chroma + disk.|

## Intents (admin)

CRUD at `/api/intents`. Each intent has a name, training examples, and an
optional `response_template` injected into the LLM system prompt when matched.

## Users (admin)

CRUD at `/api/users`. Roles: `admin`, `agent`, `user`.

## API keys (admin)

`PUT /api/api-keys` upserts an external secret (e.g. `openai`).
`POST /api/api-keys/{provider}/test` validates the key (currently OpenAI).

## Live agent

| Method | Path                                                | Notes                            |
| ------ | --------------------------------------------------- | -------------------------------- |
| GET    | `/api/agent/queue`                                  | Sessions awaiting an agent.       |
| POST   | `/api/agent/claim`                                  | Pops the next session.            |
| GET    | `/api/agent/conversations/{session_id}/messages`    | Full transcript.                  |
| POST   | `/api/agent/conversations/{session_id}/reply`       | Sends a message **as the agent**. |
| POST   | `/api/agent/conversations/{session_id}/close`       | Closes the conversation.          |

## Analytics (admin)

`GET /api/analytics/overview?days=7` — top intents, frequently unanswered
queries, escalation rate, feedback counts, average response time.
