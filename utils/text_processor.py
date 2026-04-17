"""
utils/text_processor.py
────────────────────────
Pre-processing for incoming WhatsApp messages and post-processing for
outgoing AI responses to ensure they are concise, safe, and on-brand.
"""

import random
import re

from config import settings


# ── Input Pre-processing ──────────────────────────────────────────────────────

def preprocess_message(text: str) -> str:
    """
    Normalise an incoming message before passing it to the AI or safety filter.

    Steps:
      1. Strip leading/trailing whitespace.
      2. Collapse runs of whitespace to a single space.
      3. Hard-cap at 2 000 characters (should already be done by sanitize_input
         but we enforce it here too for defence-in-depth).
    """
    text = text.strip()
    text = re.sub(r'\s+', ' ', text)
    return text[:2000]


# ── Output Post-processing ────────────────────────────────────────────────────

def postprocess_response(text: str) -> str:
    """
    Format an AI-generated response for WhatsApp delivery.

    Steps:
      1. Convert Markdown bold (**word**) → WhatsApp bold (*word*).
      2. Trim to settings.max_response_length, honouring sentence boundaries.
      3. Strip trailing whitespace.
    """
    if not text:
        return get_fallback_response()

    # Convert Markdown bold to WhatsApp bold (avoid double-asterisk mangling)
    text = re.sub(r'\*\*(.*?)\*\*', r'*\1*', text)

    # Trim to the configured max response length
    max_len = settings.max_response_length
    if len(text) > max_len:
        truncated = text[:max_len]
        # Try to cut at the last sentence boundary for a natural ending
        last_period = max(truncated.rfind('.'), truncated.rfind('?'), truncated.rfind('!'))
        if last_period > int(max_len * 0.65):
            text = truncated[: last_period + 1]
        else:
            text = truncated.rstrip() + "…"

    return text.strip()


# ── Fallback Responses ────────────────────────────────────────────────────────

_FALLBACK_RESPONSES: list[str] = [
    "I'm here with you. Could you tell me a bit more about what's on your mind?",
    "Thank you for sharing that with me. I want to make sure I understand — can you say a little more?",
    (
        "I hear you, and I appreciate you reaching out. "
        "I'm having a brief moment of difficulty, but I'm still here. "
        "What's weighing on you most right now?"
    ),
    "You have my full attention. What would you like to share?",
]


def get_fallback_response() -> str:
    """Return a random warmly-worded fallback when the AI call fails."""
    return random.choice(_FALLBACK_RESPONSES)
