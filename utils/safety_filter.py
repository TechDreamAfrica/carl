"""
utils/safety_filter.py
───────────────────────
Two-tier safety screening for every incoming message.

Tier 1 – Keyword scan   : fast, deterministic, catches obvious crisis phrases.
Tier 2 – Distress check : broader vocabulary for elevated-empathy responses.

The caller decides how to act on the results; this module only classifies.
"""

import logging
import re
from typing import Tuple

logger = logging.getLogger(__name__)

# ── Tier 1 – Crisis keywords (potential self-harm / danger to life) ───────────
# Keep this list reviewed and culturally sensitive.
_CRISIS_PATTERNS: list[re.Pattern] = [
    re.compile(r'\bsuicid(e|al)\b', re.IGNORECASE),
    re.compile(r'\b(kill|end|take)\s+(my|your)self\b', re.IGNORECASE),
    re.compile(r'\bend\s+(my|this)\s+life\b', re.IGNORECASE),
    re.compile(r'\b(want|need|going)\s+to\s+die\b', re.IGNORECASE),
    re.compile(r'\bhurt(ing)?\s+(my|your)self\b', re.IGNORECASE),
    re.compile(r'\bself[\s-]?harm\b', re.IGNORECASE),
    re.compile(r'\bcutting\s+(my|your)self\b', re.IGNORECASE),
    re.compile(r'\boverdos(e|ing)\b', re.IGNORECASE),
    re.compile(r'\bnot\s+worth\s+living\b', re.IGNORECASE),
    re.compile(r'\bno\s+reason\s+to\s+live\b', re.IGNORECASE),
    re.compile(r'\bbetter\s+off\s+dead\b', re.IGNORECASE),
    re.compile(r'\bending\s+it\s+(all|today|tonight)\b', re.IGNORECASE),
]

# ── Tier 1 – Safe crisis response text ───────────────────────────────────────
CRISIS_RESPONSE = (
    "I hear you, and I'm really glad you reached out. "
    "What you're feeling sounds incredibly painful — you don't have to face this alone.\n\n"
    "Please reach out to a crisis support line right now:\n"
    "• *International*: findahelpline.com\n"
    "• *US*: 988 Suicide & Crisis Lifeline — call or text *988*\n"
    "• *UK*: Samaritans — *116 123*\n"
    "• *Global*: Crisis Text Line — text HOME to *741741*\n\n"
    "You matter, and real support is available. 💙"
)

# ── Tier 2 – Distress keywords (no immediate danger, but needs extra care) ────
_DISTRESS_KEYWORDS: list[str] = [
    "overwhelmed", "hopeless", "worthless", "depressed", "depression",
    "anxious", "anxiety", "panic", "numb", "empty", "exhausted",
    "can't cope", "cannot cope", "falling apart", "breaking down",
    "giving up", "no hope", "lonely", "alone", "desperate",
    "trapped", "stuck", "burnout", "burnt out", "can't go on",
]


def check_crisis(text: str) -> Tuple[bool, str]:
    """
    Tier-1 check: returns (True, CRISIS_RESPONSE) if crisis language detected,
    otherwise (False, "").

    Logs a WARNING (without the message body) when triggered.
    """
    for pattern in _CRISIS_PATTERNS:
        if pattern.search(text):
            logger.warning("Crisis pattern matched — sending safe response.")
            return True, CRISIS_RESPONSE
    return False, ""


def check_distress(text: str) -> bool:
    """
    Tier-2 check: returns True if elevated-distress language is detected.
    Used to tag conversations and prime the LLM with extra empathy.
    """
    lower = text.lower()
    return any(kw in lower for kw in _DISTRESS_KEYWORDS)


def sanitize_input(text: str) -> str:
    """
    Strip URLs and trim the message to a safe length before processing.
    Does NOT remove user's own words — only potentially risky artefacts.
    """
    # Replace URLs with a neutral placeholder
    text = re.sub(r'https?://\S+|www\.\S+', '[link]', text)
    # Collapse excessive whitespace
    text = re.sub(r'\s{3,}', '  ', text)
    # Hard cap to prevent prompt-injection payloads or abuse
    return text[:2000].strip()
