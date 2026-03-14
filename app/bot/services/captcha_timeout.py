"""CAPTCHA timeout: kick unverified users after 60s (DB-backed challenge status)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.types import ChatMemberMember
from aiogram.utils.chat_member import ADMINS
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.captcha_repository import CaptchaRepository

logger = logging.getLogger(__name__)

CAPTCHA_TIMEOUT_SECONDS = 60


async def process_timeout_task(
    bot: Bot,
    challenge_id: int,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Load challenge from DB; if still pending, mark failed, kick user, delete messages."""
    async with session_factory() as session:
        repo = CaptchaRepository(session)
        challenge = await repo.get_by_id(challenge_id)
        if challenge is None:
            logger.warning("Timeout task: challenge_id=%s not found", challenge_id)
            return
        if challenge.status != "pending":
            logger.info("Challenge %s already resolved (status=%s); ignoring timeout.", challenge_id, challenge.status)
            return
        await repo.mark_failed(challenge_id)
        await session.commit()

    chat_id = challenge.chat_id
    user_id = challenge.user_id
    join_msg_id = challenge.join_message_id
    captcha_msg_id = challenge.captcha_message_id

    try:
        member = await bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        can_send = getattr(member, "can_send_messages", True)
        if isinstance(member, (*ADMINS, ChatMemberMember)) or can_send:
            logger.info("User %s already verified; ignoring timeout.", user_id)
            return
        logger.info("User %s timed out; kicking.", user_id)
        await bot.ban_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            until_date=datetime.now(timezone.utc) + timedelta(seconds=CAPTCHA_TIMEOUT_SECONDS),
        )
        if join_msg_id is not None:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=join_msg_id)
            except Exception as e:
                logger.warning("Failed to delete join message %s: %s", join_msg_id, e)
        if captcha_msg_id is not None:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=captcha_msg_id)
            except Exception as e:
                logger.warning("Failed to delete captcha message %s: %s", captcha_msg_id, e)
    except Exception as e:
        logger.exception("Timeout task error (user may have left): %s", e)


async def schedule_captcha_timeout(
    bot: Bot,
    challenge_id: int,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Schedule a one-shot 60s delay then run process_timeout_task."""

    async def _run() -> None:
        await asyncio.sleep(CAPTCHA_TIMEOUT_SECONDS)
        await process_timeout_task(bot, challenge_id, session_factory)

    asyncio.create_task(_run())
    logger.info("Scheduled captcha timeout for challenge_id=%s", challenge_id)
