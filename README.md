# Carl AI — Empathy-First WhatsApp Counselling Bot

Carl is a production-ready AI counselling companion that lives inside WhatsApp.
It is built with **FastAPI**, connected to **WhatsApp via Twilio**, and powered by
**OpenAI GPT-4o**.  Carl listens with warmth, reflects without judgment, and
always keeps user safety first.

---

## Project Structure

```
carl_ai/
├── main.py                     # FastAPI application entry point
├── config.py                   # Pydantic-settings configuration
├── requirements.txt
├── .env.example                # Environment variable template
├── Dockerfile
├── docker-compose.yml
├── render.yaml                 # One-click Render deploy config
│
├── database/
│   └── db.py                   # Async SQLAlchemy engine, session, Base
│
├── models/
│   ├── db_models.py            # ORM models (User, Conversation)
│   └── schemas.py              # Pydantic request/response schemas
│
├── routes/
│   ├── health.py               # GET  /health
│   └── webhook.py              # POST /webhook/whatsapp
│
├── services/
│   ├── ai_service.py           # OpenAI integration + Carl's system prompt
│   ├── conversation_service.py # DB-backed session memory
│   └── whatsapp_service.py     # Twilio send + signature validation
│
└── utils/
    ├── logger.py               # Structured logging setup
    ├── safety_filter.py        # Crisis & distress keyword filters
    └── text_processor.py       # Input pre-processing, output post-processing
```

---

## Quick Start

### 1. Clone and install dependencies

```bash
git clone <repo-url> carl_ai
cd carl_ai

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in:

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `OPENAI_MODEL` | Model name (default: `gpt-4o`) |
| `TWILIO_ACCOUNT_SID` | Found in Twilio Console |
| `TWILIO_AUTH_TOKEN` | Found in Twilio Console |
| `TWILIO_WHATSAPP_NUMBER` | Your Twilio WhatsApp number, e.g. `whatsapp:+14155238886` |
| `DATABASE_URL` | SQLite (default) or PostgreSQL URL |
| `APP_ENV` | `development` or `production` |
| `VALIDATE_TWILIO_SIGNATURE` | Set `false` for local testing, `true` in production |

### 3. Run the server locally

```bash
uvicorn main:app --reload --port 8000
```

Check it's alive:
```
GET http://localhost:8000/health
```

---

## Connecting to WhatsApp (Twilio)

### Option A — Twilio Sandbox (development / testing)

1. Log in to [Twilio Console](https://console.twilio.com).
2. Navigate to **Messaging → Try it out → Send a WhatsApp message**.
3. Follow the sandbox join instructions (send the join code from your phone).
4. Under **Sandbox settings**, set:
   - **When a message comes in** → `https://<your-ngrok-url>/webhook/whatsapp`
   - Method: `HTTP POST`

### Option B — Production WhatsApp Sender

1. Apply for a WhatsApp Business Account via Twilio.
2. Once approved, set the webhook URL in Twilio Console to your live server URL.

### Exposing localhost for testing (ngrok)

```bash
# Install ngrok: https://ngrok.com
ngrok http 8000
```

Copy the `https://xxxx.ngrok.io` URL and paste it into Twilio as `<url>/webhook/whatsapp`.

> **Important:** Set `VALIDATE_TWILIO_SIGNATURE=false` in `.env` when using ngrok,
> because the URL Twilio signs against must exactly match what you configured.

---

## Message Flow

```
User (WhatsApp)
    │
    ▼
Twilio WhatsApp API
    │  POST /webhook/whatsapp
    ▼
FastAPI (Carl)
    ├─ Signature validation (production)
    ├─ Input sanitisation
    ├─ Safety filter — Tier 1 (crisis keywords)  → immediate safe reply
    ├─ Safety filter — Tier 2 (distress keywords) → elevated empathy mode
    ├─ Load conversation history (SQLite / PostgreSQL)
    ├─ OpenAI GPT-4o — generate empathetic response
    ├─ Save both turns to database
    └─ Send reply via Twilio REST API
         │
         ▼
    User (WhatsApp)
```

---

## Running with Docker

```bash
# Build and start
docker compose up --build

# Run in background
docker compose up -d --build
```

The container mounts a volume for the SQLite database so data persists across restarts.

To use PostgreSQL instead, uncomment the `db` service in `docker-compose.yml` and
update `DATABASE_URL` in your `.env`.

---

## Deploying to Render

1. Push the project to a GitHub repository.
2. Connect the repository in [Render](https://render.com).
3. Render will detect `render.yaml` and auto-configure the service.
4. Add secret environment variables in the Render dashboard
   (`OPENAI_API_KEY`, `TWILIO_*`, `DATABASE_URL`).
5. Once deployed, copy the `https://carl-ai.onrender.com/webhook/whatsapp` URL into Twilio.

---

## Safety Architecture

Carl implements a two-tier safety system:

| Tier | Mechanism | Action |
|---|---|---|
| **1 — Crisis** | Regex keyword scan (suicide, self-harm, etc.) | Immediate compassionate reply + crisis helpline numbers |
| **2 — Distress** | Broader vocabulary match (overwhelmed, hopeless, etc.) | Elevated-empathy mode injected into LLM system prompt |

No detailed crisis information or harmful instructions are ever generated.
The system prompt explicitly prohibits clinical diagnoses and medical advice.

---

## Environment Variables Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | ✅ | — | OpenAI secret key |
| `OPENAI_MODEL` | | `gpt-4o` | Chat Completions model |
| `TWILIO_ACCOUNT_SID` | ✅ | — | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | ✅ | — | Twilio Auth Token |
| `TWILIO_WHATSAPP_NUMBER` | ✅ | — | `whatsapp:+1...` format |
| `DATABASE_URL` | | SQLite | SQLAlchemy async URL |
| `APP_ENV` | | `development` | `development` / `production` |
| `LOG_LEVEL` | | `INFO` | Python logging level |
| `MAX_CONVERSATION_HISTORY` | | `20` | Messages kept as LLM context |
| `MAX_RESPONSE_LENGTH` | | `1500` | Max characters per reply |
| `VALIDATE_TWILIO_SIGNATURE` | | `true` | Enforce Twilio signature check |

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `POST` | `/webhook/whatsapp` | Twilio WhatsApp webhook |
| `GET` | `/docs` | Swagger UI (development only) |

---

## License

MIT — see `LICENSE`.
