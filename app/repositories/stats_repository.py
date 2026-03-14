"""Repository for chat statistics using normalized Chat and captcha_challenges."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.captcha import CaptchaChallenge
from app.db.models.core import Chat


class StatsRepository:
    """Per-chat stats: total_joins from chats, verified from captcha_challenges with status='passed'."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_stats(self, chat_id: int | str) -> dict[str, int | str]:
        """Return total_joins, verified_users, and start_date for the chat.
        total_joins from chats.total_joins; verified from count of captcha_challenges where status='passed'.
        """
        cid = int(chat_id)
        chat_result = await self._session.execute(select(Chat).where(Chat.chat_id == cid))
        chat = chat_result.scalar_one_or_none()
        total_joins = chat.total_joins if chat else 0

        verified_result = await self._session.execute(
            select(func.count())
            .select_from(CaptchaChallenge)
            .where(
                CaptchaChallenge.chat_id == cid,
                CaptchaChallenge.status == "passed",
            )
        )
        verified = verified_result.scalar() or 0

        return {
            "total_joins": total_joins,
            "verified_users": verified,
            "start_date": "N/A",
        }
