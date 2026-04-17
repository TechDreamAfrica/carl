"""
routes/webhook.py
──────────────────
POST /webhook/whatsapp

Receives incoming WhatsApp messages forwarded by Twilio, processes them
through Carl's AI pipeline, and sends a reply back via WhatsApp.

Request flow:
  1. Validate X-Twilio-Signature (production only).
  2. Parse & sanitise the incoming message.
  3. Tier-1 safety check → immediate crisis response if triggered.
  4. Load conversation history from the database.
  5. Generate AI response (with distress-elevated empathy if Tier-2 hit).
  6. Persist both turns; send reply via Twilio.
"""

import logging

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.db import get_db
from services.ai_service import generate_response
from services.conversation_service import (
    get_conversation_history,
    get_or_create_user,
    save_message,
)
from services.whatsapp_service import send_whatsapp_message, validate_twilio_signature
from utils.safety_filter import check_crisis, check_distress, sanitize_input
from utils.text_processor import preprocess_message

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/whatsapp", status_code=200)
async def whatsapp_webhook(
    request: Request,
    # Twilio sends form-encoded POST data; FastAPI extracts named fields via Form()
    From: str = Form(...),
    Body: str = Form(...),
    MessageSid: str = Form(...),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Entry point for all inbound WhatsApp messages from Twilio.

    Twilio requires a 200 OK response quickly; the reply is sent asynchronously
    via the Twilio REST API (not via TwiML in the response body).
    """
    # ── 1. Signature validation ───────────────────────────────────────────────
    if settings.validate_twilio_signature and settings.app_env == "production":
        signature = request.headers.get("X-Twilio-Signature", "")
        # We need the raw form dict for validation (re-reading is safe; FastAPI caches it)
        form_data = dict(await request.form())
        # Use the full URL Twilio posted to (must match exactly what is configured)
        webhook_url = str(request.url)
        if not validate_twilio_signature(webhook_url, form_data, signature):
            logger.warning(f"Failed Twilio signature validation from {request.client}")
            raise HTTPException(status_code=403, detail="Forbidden: invalid Twilio signature")

    # ── 2. Parse & sanitise ───────────────────────────────────────────────────
    # Strip "whatsapp:" prefix for storage; keep original for sending reply
    phone_number = From.removeprefix("whatsapp:").strip()
    raw_body = Body

    logger.info(f"Incoming message | from={phone_number} | sid={MessageSid} | preview={raw_body[:60]!r}")

    clean_message = preprocess_message(sanitize_input(raw_body))
    if not clean_message:
        # Empty or whitespace-only message — acknowledge silently
        return Response(content="", media_type="text/xml")

    # ── 3. Ensure user record exists ──────────────────────────────────────────
    await get_or_create_user(db, phone_number)

    # ── 4. Tier-1 safety check (crisis) ──────────────────────────────────────
    is_crisis, crisis_text = check_crisis(clean_message)
    if is_crisis:
        await save_message(db, phone_number, "user", clean_message, mood_tag="crisis", is_flagged=True)
        await save_message(db, phone_number, "assistant", crisis_text, mood_tag="crisis")
        await send_whatsapp_message(From, crisis_text)
        logger.warning(f"Crisis response dispatched to {phone_number}")
        return Response(content="", media_type="text/xml")

    # ── 5. Tier-2 distress check ──────────────────────────────────────────────
    is_distress = check_distress(clean_message)
    mood_tag = "distress" if is_distress else "neutral"

    # ── 6. Load conversation history ──────────────────────────────────────────
    history = await get_conversation_history(db, phone_number)

    # ── 7. Generate AI response ───────────────────────────────────────────────
    ai_reply = await generate_response(
        phone_number=phone_number,
        user_message=clean_message,
        conversation_history=history,
        is_distress=is_distress,
    )

    # ── 8. Persist both turns ─────────────────────────────────────────────────
    await save_message(db, phone_number, "user", clean_message, mood_tag=mood_tag)
    await save_message(db, phone_number, "assistant", ai_reply, mood_tag=mood_tag)

    # ── 9. Send reply ─────────────────────────────────────────────────────────
    sent = await send_whatsapp_message(From, ai_reply)
    if not sent:
        logger.error(f"Failed to send WhatsApp reply to {phone_number}")

    # Return empty 200 — Twilio does not need a TwiML body when we use REST API
    return Response(content="", media_type="text/xml")
