"""Captcha challenge model."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.core import Chat, User


class CaptchaChallenge(Base):
    """Captcha challenge model."""

    __tablename__ = "captcha_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.chat_id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)

    # Status: 'pending', 'passed', 'failed'
    status: Mapped[str] = mapped_column(String(50), nullable=False, server_default="pending")

    # Message ID record, for subsequent deletion
    captcha_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    join_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    chat: Mapped["Chat"] = relationship(
        "Chat",
        back_populates="captcha_challenges",
        foreign_keys="[CaptchaChallenge.chat_id]",
    )
    user: Mapped["User"] = relationship(
        "User",
        foreign_keys="[CaptchaChallenge.user_id]",
    )
