"""
main.py
────────
Carl AI Counselling Bot — FastAPI application entry point.

Start the server:
  uvicorn main:app --host 0.0.0.0 --port 8000 --reload   (development)
  uvicorn main:app --host 0.0.0.0 --port 8000             (production)
"""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from database.db import init_db
from routes.dashboard import router as dashboard_router
from routes.health import router as health_router
from routes.webhook import router as webhook_router
from utils.logger import setup_logging

STATIC_DIR = Path(__file__).parent / "static"

# ── Logging ───────────────────────────────────────────────────────────────────
setup_logging()
logger = logging.getLogger(__name__)


# ── Lifespan (startup / shutdown hooks) ───────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ────────────────────────────────────────────────────────────
    logger.info("Carl AI starting up…")
    await init_db()
    logger.info(f"Running in [{settings.app_env}] mode.")
    yield
    # ── Shutdown ───────────────────────────────────────────────────────────
    logger.info("Carl AI shutting down.")


# ── Application ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Carl AI Counselling Bot",
    description=(
        "An empathy-driven AI counselling companion delivered over WhatsApp. "
        "Powered by OpenAI and Twilio."
    ),
    version="1.0.0",
    lifespan=lifespan,
    # Disable interactive docs in production to reduce attack surface
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url="/redoc" if settings.app_env != "production" else None,
)

# ── Middleware ─────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.app_env == "development" else [],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

# ── Static files ──────────────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(health_router, tags=["Monitoring"])
app.include_router(webhook_router, prefix="/webhook", tags=["WhatsApp Webhook"])
app.include_router(dashboard_router, prefix="/api", tags=["Dashboard"])


@app.get("/", include_in_schema=False)
async def serve_dashboard() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")
