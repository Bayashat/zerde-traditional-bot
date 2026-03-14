"""New chat member handler: restrict, send CAPTCHA, schedule timeout."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.types import (
    ChatPermissions,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.bot.callback_data import VerifyCallbackData
from app.bot.services.captcha_timeout import schedule_captcha_timeout
from app.bot.services.translations import get_translated_text
from app.repositories.captcha_repository import CaptchaRepository

logger = logging.getLogger(__name__)
router = Router(name="members")


@router.message(F.new_chat_members)
async def handle_new_member(
    message: Message,
    session: AsyncSession,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Mute new members, send verification message with inline button, persist challenge, schedule timeout."""
    chat_id = message.chat.id if message.chat else None
    joined_msg_id = message.message_id
    if not chat_id or not message.new_chat_members:
        return
    bot = message.bot
    for user in message.new_chat_members:
        if user.is_bot:
            continue
        user_id = user.id
        try:
            await bot.restrict_chat_member(
                chat_id=chat_id,
                user_id=user_id,
                permissions=ChatPermissions(can_send_messages=False),
            )
            repo = CaptchaRepository(session)
            await repo.ensure_user(
                user_id=user_id,
                username=user.username,
                first_name=user.first_name or "User",
            )
            await repo.ensure_chat_and_increment_joins(chat_id, title=message.chat.title if message.chat else None)

            first_name = user.first_name or "User"
            mention = user.mention_html(name=first_name)
            text = get_translated_text("welcome_verification", MENTION=mention)
            sent = await message.reply(text)
            if not sent or not sent.message_id:
                continue

            challenge = await repo.create_challenge(
                chat_id=chat_id,
                user_id=user_id,
                captcha_message_id=sent.message_id,
                join_message_id=joined_msg_id,
            )
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="🥺 Мен адаммын",
                            callback_data=VerifyCallbackData(challenge_id=challenge.id).pack(),
                        )
                    ],
                ]
            )
            await bot.edit_message_reply_markup(
                chat_id=chat_id,
                message_id=sent.message_id,
                reply_markup=keyboard,
            )
            await schedule_captcha_timeout(bot, challenge.id, session_factory)
            logger.info("New member verification sent user_id=%s challenge_id=%s", user_id, challenge.id)
        except Exception as e:
            logger.exception("handle_new_member error: %s", e)
            try:
                await message.reply(get_translated_text("error_occurred"))
            except Exception:
                pass
