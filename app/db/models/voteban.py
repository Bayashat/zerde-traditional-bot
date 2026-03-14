"""Vote-to-ban session and votes models."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.core import Chat, User


class VoteSession(Base):
    """一次完整的投票踢人事件"""

    __tablename__ = "vote_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chats.chat_id", ondelete="CASCADE"), nullable=False)
    target_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)
    initiator_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)

    # 消息 ID，用于动态更新按钮和事后删除
    poll_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    target_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)  # 违规的那句话

    # 状态: 'active', 'banned', 'forgiven'
    status: Mapped[str] = mapped_column(String(50), nullable=False, server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # 关联关系
    chat: Mapped["Chat"] = relationship(
        "Chat",
        back_populates="vote_sessions",
        foreign_keys="[VoteSession.chat_id]",
    )
    target_user: Mapped["User"] = relationship(
        "User",
        foreign_keys="[VoteSession.target_user_id]",
    )
    initiator_user: Mapped["User"] = relationship(
        "User",
        foreign_keys="[VoteSession.initiator_user_id]",
    )
    votes: Mapped[list["Vote"]] = relationship(
        "Vote",
        back_populates="session",
        cascade="all, delete-orphan",
        foreign_keys="[Vote.session_id]",
    )


class Vote(Base):
    """投票事件中的单张选票"""

    __tablename__ = "votes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("vote_sessions.id", ondelete="CASCADE"), nullable=False)
    voter_user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False)

    # 选项: 'ban' 或 'forgive'
    choice: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # 关联关系
    session: Mapped["VoteSession"] = relationship(
        "VoteSession",
        back_populates="votes",
        foreign_keys="[Vote.session_id]",
    )
    voter: Mapped["User"] = relationship(
        "User",
        foreign_keys="[Vote.voter_user_id]",
    )
