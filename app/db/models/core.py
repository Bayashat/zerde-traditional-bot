"""Core Chat and User models (no imports from captcha/voteban to avoid circular imports)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.captcha import CaptchaChallenge
    from app.db.models.voteban import VoteSession


class Chat(Base):
    """Telegram chats table."""

    __tablename__ = "chats"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    total_joins: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    # 关联关系 (方便直接通过 chat 对象获取它的验证记录或投票会话)
    captcha_challenges: Mapped[list["CaptchaChallenge"]] = relationship(
        "CaptchaChallenge",
        back_populates="chat",
        cascade="all, delete-orphan",
        foreign_keys="[CaptchaChallenge.chat_id]",
    )
    vote_sessions: Mapped[list["VoteSession"]] = relationship(
        "VoteSession",
        back_populates="chat",
        cascade="all, delete-orphan",
        foreign_keys="[VoteSession.chat_id]",
    )


class User(Base):
    """Telegram users table."""

    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str] = mapped_column(String(255), nullable=False, server_default="User")
