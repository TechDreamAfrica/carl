"""
models/db_models.py
───────────────────
SQLAlchemy ORM models for storage of users and conversation history.

Tables:
  users         – one row per unique WhatsApp number
  conversations – append-only message log (user + assistant turns)
"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.db import Base


class User(Base):
    __tablename__ = "users"

    # Phone number without the "whatsapp:" prefix, e.g. "+447911123456"
    phone_number: Mapped[str] = mapped_column(String(20), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )
    # Loose JSON-like blob stored as text for lightweight preference tracking
    preferences: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="user", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<User phone={self.phone_number}>"


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # FK to User
    phone_number: Mapped[str] = mapped_column(
        String(20), ForeignKey("users.phone_number", ondelete="CASCADE"), nullable=False
    )

    # "user" or "assistant"
    role: Mapped[str] = mapped_column(String(20), nullable=False)

    content: Mapped[str] = mapped_column(Text, nullable=False)

    timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, index=True
    )

    # Lightweight mood classification ("distress", "crisis", "neutral", …)
    mood_tag: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # True when a crisis keyword / classifier was triggered
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="conversations")

    def __repr__(self) -> str:
        return f"<Conversation id={self.id} role={self.role} phone={self.phone_number}>"
