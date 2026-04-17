"""
routes/dashboard.py
────────────────────
Internal dashboard API — powers the admin web UI.

GET  /api/stats                  – Aggregate metrics
GET  /api/users                  – All users with message counts
GET  /api/conversations/{phone}  – Full conversation for one user
POST /api/chat                   – Test chat endpoint (bypasses Twilio)
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.db import get_db
from models.db_models import Conversation, User
from services.ai_service import generate_response
from services.conversation_service import (
    get_conversation_history,
    get_or_create_user,
    save_message,
)
from utils.safety_filter import check_crisis, check_distress, sanitize_input
from utils.text_processor import preprocess_message

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    total_users = (
        await db.execute(select(func.count()).select_from(User))
    ).scalar() or 0

    total_messages = (
        await db.execute(select(func.count()).select_from(Conversation))
    ).scalar() or 0

    flagged_count = (
        await db.execute(
            select(func.count())
            .select_from(Conversation)
            .where(Conversation.is_flagged == True)  # noqa: E712
        )
    ).scalar() or 0

    mood_rows = await db.execute(
        select(Conversation.mood_tag, func.count()).group_by(Conversation.mood_tag)
    )
    mood_breakdown = {(row[0] or "unknown"): row[1] for row in mood_rows}

    return {
        "total_users": total_users,
        "total_messages": total_messages,
        "flagged_count": flagged_count,
        "mood_breakdown": mood_breakdown,
    }


@router.get("/users")
async def list_users(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(
            User.phone_number,
            User.created_at,
            func.count(Conversation.id).label("message_count"),
            func.max(Conversation.timestamp).label("last_active"),
        )
        .outerjoin(Conversation, User.phone_number == Conversation.phone_number)
        .group_by(User.phone_number)
        .order_by(desc(func.max(Conversation.timestamp)))
    )
    return [
        {
            "phone_number": r.phone_number,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "message_count": r.message_count,
            "last_active": r.last_active.isoformat() if r.last_active else None,
        }
        for r in rows
    ]


@router.get("/conversations/{phone_number}")
async def get_conversation(phone_number: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Conversation)
        .where(Conversation.phone_number == phone_number)
        .order_by(Conversation.timestamp)
    )
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "timestamp": m.timestamp.isoformat(),
            "mood_tag": m.mood_tag,
            "is_flagged": m.is_flagged,
        }
        for m in result.scalars().all()
    ]


class ChatRequest(BaseModel):
    phone_number: str
    message: str


@router.post("/chat")
async def test_chat(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    clean = preprocess_message(sanitize_input(req.message))
    if not clean:
        raise HTTPException(status_code=400, detail="Empty message")

    await get_or_create_user(db, req.phone_number)

    is_crisis, crisis_text = check_crisis(clean)
    if is_crisis:
        await save_message(db, req.phone_number, "user", clean, mood_tag="crisis", is_flagged=True)
        await save_message(db, req.phone_number, "assistant", crisis_text, mood_tag="crisis")
        return {"reply": crisis_text, "is_flagged": True, "mood_tag": "crisis"}

    is_distress = check_distress(clean)
    mood_tag = "distress" if is_distress else "neutral"

    history = await get_conversation_history(db, req.phone_number)
    ai_reply = await generate_response(
        phone_number=req.phone_number,
        user_message=clean,
        conversation_history=history,
        is_distress=is_distress,
    )

    await save_message(db, req.phone_number, "user", clean, mood_tag=mood_tag)
    await save_message(db, req.phone_number, "assistant", ai_reply, mood_tag=mood_tag)

    return {"reply": ai_reply, "is_flagged": False, "mood_tag": mood_tag}
