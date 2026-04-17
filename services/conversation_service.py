"""
services/conversation_service.py
──────────────────────────────────
Database-backed conversation management.

Responsibilities:
  • Ensure a User row exists for every phone number (upsert pattern).
  • Retrieve recent conversation history as a list of role/content dicts
    ready to be injected into the OpenAI messages array.
  • Persist each user and assistant turn after the response is generated.
"""

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models.db_models import Conversation, User

logger = logging.getLogger(__name__)


async def get_or_create_user(db: AsyncSession, phone_number: str) -> User:
    """Return the User record for *phone_number*, creating it if absent."""
    result = await db.execute(
        select(User).where(User.phone_number == phone_number)
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = User(phone_number=phone_number)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        logger.info(f"New user registered: {phone_number}")

    return user


async def get_conversation_history(
    db: AsyncSession,
    phone_number: str,
    limit: Optional[int] = None,
) -> list[dict[str, Any]]:
    """
    Return the *limit* most recent messages for *phone_number* in
    chronological order, shaped as {"role": ..., "content": ...} dicts.

    These are passed directly to the OpenAI messages array as context.
    """
    if limit is None:
        limit = settings.max_conversation_history

    result = await db.execute(
        select(Conversation)
        .where(Conversation.phone_number == phone_number)
        .order_by(desc(Conversation.timestamp))
        .limit(limit)
    )
    rows = list(reversed(result.scalars().all()))  # oldest → newest

    return [{"role": row.role, "content": row.content} for row in rows]


async def save_message(
    db: AsyncSession,
    phone_number: str,
    role: str,
    content: str,
    mood_tag: Optional[str] = None,
    is_flagged: bool = False,
) -> Conversation:
    """
    Append a single message turn to the conversation log.

    Args:
        phone_number: E.164 phone (FK to users).
        role:         "user" or "assistant".
        content:      The message text.
        mood_tag:     Optional classifier label ("crisis", "distress", …).
        is_flagged:   True when crisis patterns were detected.
    """
    msg = Conversation(
        phone_number=phone_number,
        role=role,
        content=content,
        timestamp=datetime.utcnow(),
        mood_tag=mood_tag,
        is_flagged=is_flagged,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    logger.debug(f"Saved {role} message (id={msg.id}) for {phone_number}")
    return msg
