"""
models/schemas.py
─────────────────
Pydantic v2 schemas used for request validation and internal data contracts.
These are NOT the SQLAlchemy ORM models — see models/db_models.py for those.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ── Incoming WhatsApp webhook payload ─────────────────────────────────────────
class WhatsAppIncoming(BaseModel):
    """
    Represents the parsed body of a Twilio WhatsApp webhook POST.
    Twilio sends form-encoded data; FastAPI Form() extracts these fields.
    """

    from_number: str = Field(..., description="Sender's WhatsApp number (E.164 format)")
    body: str = Field(..., description="Raw message text")
    message_sid: str = Field(..., description="Unique Twilio message identifier")
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("from_number", mode="before")
    @classmethod
    def strip_whatsapp_prefix(cls, v: str) -> str:
        """Store phone numbers without the 'whatsapp:' prefix."""
        return v.removeprefix("whatsapp:").strip()


# ── Internal conversation message ─────────────────────────────────────────────
class ConversationMessage(BaseModel):
    """A single turn in the conversation history sent to the LLM."""

    role: str  # "user" | "assistant" | "system"
    content: str


# ── AI service request ────────────────────────────────────────────────────────
class AIRequest(BaseModel):
    phone_number: str
    user_message: str
    history: list[ConversationMessage]


# ── AI service response ───────────────────────────────────────────────────────
class AIResponse(BaseModel):
    response: str
    is_flagged: bool = False
    mood_tag: Optional[str] = None


# ── Health check ─────────────────────────────────────────────────────────────
class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timestamp: str
