"""
services/whatsapp_service.py
─────────────────────────────
Async wrapper around the Twilio REST API for sending WhatsApp messages.

The Twilio Python SDK is synchronous.  We run the blocking call inside
asyncio.to_thread() so it does not block the FastAPI event loop.
"""

import asyncio
import logging

from twilio.base.exceptions import TwilioRestException
from twilio.request_validator import RequestValidator
from twilio.rest import Client

from config import settings

logger = logging.getLogger(__name__)

# ── Lazy singleton client ─────────────────────────────────────────────────────
_twilio_client: Client | None = None


def _get_client() -> Client:
    global _twilio_client
    if _twilio_client is None:
        _twilio_client = Client(settings.twilio_account_sid, settings.twilio_auth_token)
    return _twilio_client


# ── Send message (async) ──────────────────────────────────────────────────────

def _send_sync(to: str, body: str) -> bool:
    """Blocking Twilio send — executed in a thread pool by send_whatsapp_message."""
    if not to.startswith("whatsapp:"):
        to = f"whatsapp:{to}"

    try:
        msg = _get_client().messages.create(
            from_=settings.twilio_whatsapp_number,
            to=to,
            body=body,
        )
        logger.info(f"WhatsApp message sent to {to} | SID={msg.sid}")
        return True
    except TwilioRestException as exc:
        logger.error(f"Twilio error sending to {to}: {exc}")
        return False


async def send_whatsapp_message(to: str, body: str) -> bool:
    """
    Send *body* to *to* via Twilio WhatsApp — non-blocking async wrapper.

    Returns True on success, False on Twilio error.
    """
    return await asyncio.to_thread(_send_sync, to, body)


# ── Signature validation ──────────────────────────────────────────────────────

def validate_twilio_signature(url: str, params: dict, signature: str) -> bool:
    """
    Verify the X-Twilio-Signature header to confirm the request originates
    from Twilio and has not been tampered with.

    Should be called before processing any webhook payload in production.
    """
    validator = RequestValidator(settings.twilio_auth_token)
    return validator.validate(url, params, signature)
