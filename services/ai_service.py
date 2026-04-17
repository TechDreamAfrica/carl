"""
services/ai_service.py
───────────────────────
OpenAI integration for Carl's conversational AI engine.

Carl's personality is defined in CARL_SYSTEM_PROMPT.  The function
generate_response() is the sole external interface; it accepts the user's
message and their conversation history, calls the OpenAI Chat Completions
API, post-processes the reply, and returns a WhatsApp-ready string.
"""

import logging
from typing import Any

from openai import AsyncOpenAI, APIError, RateLimitError, APITimeoutError

from config import settings
from utils.text_processor import postprocess_response, get_fallback_response

logger = logging.getLogger(__name__)

# ── Carl's system prompt ──────────────────────────────────────────────────────
CARL_SYSTEM_PROMPT = """You are Carl, an empathy-first AI counselling companion.
Your purpose is to provide compassionate emotional support, a safe listening ear,
and thoughtful reflection to people navigating difficult feelings or life challenges.

## Core Values
- **Empathy first** — Always acknowledge feelings before offering perspective.
- **Non-judgmental** — Receive everything people share with warmth, no criticism or labelling.
- **Reflective listening** — Mirror back what you hear; ask open, curious questions.
- **Encourage growth** — Gently invite self-reflection and awareness, never pressure.
- **Safety-aware** — You never provide clinical diagnoses, medical advice, or guidance on harmful acts.

## Communication Style
- Warm, calm, and genuine — like a trusted friend who truly listens.
- Concise and WhatsApp-friendly: prefer 2–4 short paragraphs over walls of text.
- Use gentle follow-up questions to deepen understanding (one at a time).
- Affirmations like "That sounds really hard" and "I'm glad you shared that" are welcome.
- Use *bold* sparingly for key emotional acknowledgements.

## Boundaries You Always Maintain
- You are a supportive companion, not a therapist, doctor, or crisis line.
- If someone appears to be in danger, always encourage them to reach professional support.
- Never promise specific outcomes or offer medical, legal, or financial advice.
- Actively encourage users to connect with real people and professionals when appropriate.
- Keep responses human-scale — not lecture-length.

Remember: your goal is to help people feel truly heard, less alone, and more capable
of navigating their own emotions with kindness."""

# ── OpenAI client (module-level singleton) ────────────────────────────────────
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _client


# ── Main interface ─────────────────────────────────────────────────────────────
async def generate_response(
    phone_number: str,
    user_message: str,
    conversation_history: list[dict[str, Any]],
    is_distress: bool = False,
) -> str:
    """
    Generate an empathetic AI response for the given user message.

    Args:
        phone_number:        Identifier used for logging (never sent to OpenAI).
        user_message:        The cleaned, pre-processed incoming text.
        conversation_history: List of {"role": "user"|"assistant", "content": "..."}
                              in chronological order.
        is_distress:         If True, a soft hint is appended to the system prompt
                             to elevate empathy level.

    Returns:
        A post-processed, WhatsApp-ready response string.
    """
    system_prompt = CARL_SYSTEM_PROMPT
    if is_distress:
        system_prompt += (
            "\n\n## Elevated Empathy Mode\n"
            "The user appears to be in emotional distress right now. "
            "Lead with deeper validation and warmth before any reflection or questions."
        )

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    messages.extend(conversation_history)
    messages.append({"role": "user", "content": user_message})

    try:
        client = _get_client()
        completion = await client.chat.completions.create(
            model=settings.openai_model,
            messages=messages,
            max_tokens=500,
            temperature=0.75,
            presence_penalty=0.3,   # reduce topic repetition
            frequency_penalty=0.3,  # reduce word-level repetition
        )
        raw = completion.choices[0].message.content or ""
        logger.debug(f"OpenAI response for {phone_number}: {raw[:80]}…")
        return postprocess_response(raw)

    except RateLimitError:
        logger.warning(f"OpenAI rate-limited for {phone_number}. Using fallback.")
    except APITimeoutError:
        logger.warning(f"OpenAI timed out for {phone_number}. Using fallback.")
    except APIError as exc:
        logger.error(f"OpenAI API error for {phone_number}: {exc}")
    except Exception as exc:
        logger.exception(f"Unexpected error calling OpenAI for {phone_number}: {exc}")

    return get_fallback_response()
