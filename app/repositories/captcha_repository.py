"""Repository for CAPTCHA challenges and core Chat/User upserts."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.captcha import CaptchaChallenge
from app.db.models.core import Chat, User


class CaptchaRepository:
    """CAPTCHA challenge CRUD and Chat/User existence for join flow."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure_user(self, user_id: int, username: str | None, first_name: str) -> None:
        """Upsert user by Telegram user_id."""
        stmt = (
            insert(User)
            .values(user_id=user_id, username=username, first_name=first_name or "User")
            .on_conflict_do_update(
                index_elements=["user_id"],
                set_={"username": username, "first_name": first_name or "User"},
            )
        )
        await self._session.execute(stmt)

    async def ensure_chat_and_increment_joins(self, chat_id: int, title: str | None = None) -> None:
        """Insert chat or increment total_joins; optionally set title."""
        stmt = (
            insert(Chat)
            .values(chat_id=chat_id, title=title, total_joins=1)
            .on_conflict_do_update(
                index_elements=["chat_id"],
                set_={"total_joins": Chat.total_joins + 1},
            )
        )
        await self._session.execute(stmt)

    async def create_challenge(
        self,
        chat_id: int,
        user_id: int,
        captcha_message_id: int,
        join_message_id: int,
    ) -> CaptchaChallenge:
        """Create a pending CAPTCHA challenge; returns the entity with id set after flush."""
        challenge = CaptchaChallenge(
            chat_id=chat_id,
            user_id=user_id,
            status="pending",
            captcha_message_id=captcha_message_id,
            join_message_id=join_message_id,
        )
        self._session.add(challenge)
        await self._session.flush()
        return challenge

    async def get_by_id(self, challenge_id: int) -> CaptchaChallenge | None:
        """Load challenge by primary key."""
        result = await self._session.execute(select(CaptchaChallenge).where(CaptchaChallenge.id == challenge_id))
        return result.scalar_one_or_none()

    async def mark_passed(self, challenge_id: int) -> None:
        """Set challenge status to passed."""
        result = await self._session.execute(select(CaptchaChallenge).where(CaptchaChallenge.id == challenge_id))
        challenge = result.scalar_one_or_none()
        if challenge:
            challenge.status = "passed"

    async def mark_failed(self, challenge_id: int) -> None:
        """Set challenge status to failed."""
        result = await self._session.execute(select(CaptchaChallenge).where(CaptchaChallenge.id == challenge_id))
        challenge = result.scalar_one_or_none()
        if challenge:
            challenge.status = "failed"

    async def count_passed_by_chat(self, chat_id: int) -> int:
        """Return count of challenges with status='passed' for the chat."""
        result = await self._session.execute(
            select(func.count())
            .select_from(CaptchaChallenge)
            .where(
                CaptchaChallenge.chat_id == chat_id,
                CaptchaChallenge.status == "passed",
            )
        )
        return result.scalar() or 0
