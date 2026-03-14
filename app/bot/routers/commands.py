"""Command handlers: /start, /help, /support, /ping, /stats, /voteban."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, User
from aiogram.utils.chat_member import ADMINS
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import VoteBanCallbackData
from app.bot.services.translations import (
    VOTEBAN_THRESHOLD,
    get_translated_text,
)
from app.repositories.stats_repository import StatsRepository
from app.repositories.vote_repository import VoteRepository

logger = logging.getLogger(__name__)
router = Router(name="commands")


def _get_lang(message: Message) -> str:
    return (message.from_user and message.from_user.language_code) or "kk"


def _mention_user(user: User | None, fallback: str = "Someone") -> str:
    """Use aiogram User.mention_html for safe HTML mentions."""
    if user is None:
        return fallback
    return user.mention_html(name=user.first_name or "User")


@router.message(F.chat.type == "private")
async def handle_private(message: Message, session: AsyncSession) -> None:
    """Send private_message when user DMs the bot."""
    text = get_translated_text("private_message")
    await message.answer(text)


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    """Handle /start."""
    text = get_translated_text("start_message")
    await message.answer(text)


@router.message(Command("help"))
async def cmd_help(message: Message, session: AsyncSession) -> None:
    """Handle /help."""
    text = get_translated_text("help_message")
    await message.answer(text)


@router.message(Command("support"))
async def cmd_support(message: Message, session: AsyncSession) -> None:
    """Handle /support."""
    text = get_translated_text("support_message")
    await message.answer(text)


@router.message(Command("ping"))
async def cmd_ping(message: Message, session: AsyncSession) -> None:
    """Handle /ping."""
    await message.answer("<b>🏓 Pong! Server is up.</b>")


@router.message(Command("stats"))
async def cmd_stats(message: Message, session: AsyncSession) -> None:
    """Admin-only: reply with chat stats."""
    chat_id = message.chat.id if message.chat else None
    user_id = message.from_user.id if message.from_user else None
    if not chat_id or user_id is None:
        await message.reply(get_translated_text("stats_error"))
        return
    try:
        member = await message.bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        if not isinstance(member, ADMINS):
            await message.reply(get_translated_text("stats_admin_only"))
            return
        stats_repo = StatsRepository(session)
        stats = await stats_repo.get_stats(chat_id)
        total = stats["total_joins"]
        verified = stats["verified_users"]
        start_date = stats["start_date"]
        pct = min(100, 100 * verified // max(1, total))
        if pct < 30:
            level_key = "activity_low"
        elif pct < 70:
            level_key = "activity_medium"
        else:
            level_key = "activity_high"
        activity_level = get_translated_text(level_key)
        msg = get_translated_text(
            "stats_message",
            _get_lang(message),
            start_date=start_date,
            total=total,
            verified=verified,
            activity_level=activity_level,
        )
        await message.reply(msg)
    except Exception as e:
        logger.exception("handle_stats error: %s", e)
        await message.reply(get_translated_text("stats_error"))


def _vote_keyboard(session_id: int, votes_ban: int, votes_forgive: int) -> InlineKeyboardMarkup:
    """Build inline keyboard with counts on button labels."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"👍 Ban ({votes_ban})",
                    callback_data=VoteBanCallbackData(session_id=session_id, choice="ban").pack(),
                ),
                InlineKeyboardButton(
                    text=f"👎 Forgive ({votes_forgive})",
                    callback_data=VoteBanCallbackData(session_id=session_id, choice="forgive").pack(),
                ),
            ],
        ]
    )


@router.message(Command("voteban"))
async def cmd_voteban(message: Message, session: AsyncSession) -> None:
    """Start vote-to-ban: reply to target message; create VoteSession and first vote (ban)."""
    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.reply(get_translated_text("voteban_usage"))
        return
    target = message.reply_to_message.from_user
    target_user_id = target.id
    if target_user_id == message.from_user.id:
        await message.reply(get_translated_text("voteban_self"))
        return
    chat_id = message.chat.id if message.chat else None
    if not chat_id:
        return
    try:
        member = await message.bot.get_chat_member(chat_id=chat_id, user_id=target_user_id)
        if isinstance(member, ADMINS):
            await message.reply(get_translated_text("voteban_admin"))
            return
    except Exception as e:
        logger.warning("get_chat_member failed: %s", e)
        await message.reply(get_translated_text("error_occurred"))
        return
    initiator = message.from_user
    if not initiator:
        return
    vote_repo = VoteRepository(session)
    await vote_repo.ensure_chat(
        chat_id=chat_id,
        title=message.chat.title if message.chat else None,
    )
    await vote_repo.ensure_user(
        target_user_id,
        target.username,
        target.first_name or "User",
    )
    await vote_repo.ensure_user(
        initiator.id,
        initiator.username,
        initiator.first_name or "User",
    )
    target_mention = _mention_user(target)
    initiator_mention = _mention_user(initiator)
    text = get_translated_text(
        "voteban_initiated",
        _get_lang(message),
        INITIATOR=initiator_mention,
        TARGET=target_mention,
        THRESHOLD=VOTEBAN_THRESHOLD,
        VOTES_FOR=1,
        VOTES_AGAINST=0,
    )
    sent = await message.reply_to_message.reply(text)
    if sent and sent.message_id:
        vote_session = await vote_repo.create_session(
            chat_id=chat_id,
            target_user_id=target_user_id,
            initiator_user_id=initiator.id,
            poll_message_id=sent.message_id,
            target_message_id=message.reply_to_message.message_id,
        )
        keyboard = _vote_keyboard(vote_session.id, 1, 0)
        await message.bot.edit_message_reply_markup(
            chat_id=chat_id,
            message_id=sent.message_id,
            reply_markup=keyboard,
        )
        logger.info(
            "Vote session created session_id=%s chat_id=%s target_user_id=%s", vote_session.id, chat_id, target_user_id
        )
