"""Callback handlers: verification button and vote-to-ban buttons."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram import Router, html
from aiogram.types import (
    CallbackQuery,
    ChatPermissions,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.callback_data import VerifyCallbackData, VoteBanCallbackData
from app.bot.services.captcha_timeout import CAPTCHA_TIMEOUT_SECONDS
from app.bot.services.translations import (
    VOTEBAN_FORGIVE_THRESHOLD,
    VOTEBAN_THRESHOLD,
    get_translated_text,
)
from app.repositories.vote_repository import VoteRepository

logger = logging.getLogger(__name__)
router = Router(name="callbacks")


def _lang(callback: CallbackQuery) -> str:
    return (callback.from_user and callback.from_user.language_code) or "kk"


@router.callback_query(VerifyCallbackData.filter())
async def handle_verify_callback(
    callback: CallbackQuery,
    callback_data: VerifyCallbackData,
    session: AsyncSession,
) -> None:
    """Handle verification button: only the joined user can verify; unmute and delete prompt."""
    from app.repositories.captcha_repository import CaptchaRepository

    challenge_id = callback_data.challenge_id
    repo = CaptchaRepository(session)
    challenge = await repo.get_by_id(challenge_id)
    if challenge is None:
        await callback.answer(get_translated_text("invalid_data"), show_alert=True)
        return
    if callback.from_user.id != challenge.user_id:
        await callback.answer(get_translated_text("only_user_may_verify"), show_alert=True)
        return
    if challenge.status != "pending":
        await callback.answer(get_translated_text("verification_successful"))
        return
    chat_id = callback.message.chat.id if callback.message and callback.message.chat else None
    if not chat_id:
        await callback.answer(get_translated_text("error_occurred"), show_alert=False)
        return
    bot = callback.bot
    try:
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=challenge.user_id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_audios=True,
                can_send_documents=True,
                can_send_photos=True,
                can_send_videos=True,
                can_send_video_notes=True,
                can_send_voice_notes=True,
                can_add_web_page_previews=True,
            ),
        )
        await repo.mark_passed(challenge_id)
        mention = callback.from_user.mention_html(name=callback.from_user.first_name or "User")
        await callback.answer(get_translated_text("verification_successful"))
        if challenge.join_message_id is not None:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=challenge.join_message_id)
            except Exception as e:
                logger.warning("Failed to delete join message: %s", e)
        if challenge.captcha_message_id is not None:
            try:
                await bot.delete_message(chat_id=chat_id, message_id=challenge.captcha_message_id)
            except Exception as e:
                logger.warning("Failed to delete captcha message: %s", e)
        await bot.send_message(chat_id=chat_id, text=get_translated_text("welcome_verified", MENTION=mention))
    except Exception as e:
        logger.exception("handle_verify_callback error: %s", e)
        await callback.answer("Verification failed.", show_alert=True)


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


def _user_mention_from_model(user) -> str:
    """Build tg link mention from User ORM model."""
    if user is None:
        return "—"
    name = getattr(user, "first_name", None) or "User"
    uid = getattr(user, "user_id", None)
    return html.link(value=name, link=f"tg://user?id={uid}") if uid else name


@router.callback_query(VoteBanCallbackData.filter())
async def handle_voteban_callback(
    callback: CallbackQuery,
    callback_data: VoteBanCallbackData,
    session: AsyncSession,
) -> None:
    """Record vote by session_id and choice; update message or complete with voter lists."""
    session_id = callback_data.session_id
    choice = callback_data.choice
    chat_id = callback.message.chat.id if callback.message and callback.message.chat else None
    msg_id = callback.message.message_id if callback.message else None
    if not chat_id or msg_id is None:
        await callback.answer(get_translated_text("error_occurred"), show_alert=False)
        return
    vote_repo = VoteRepository(session)
    await vote_repo.ensure_user(
        callback.from_user.id, callback.from_user.username, callback.from_user.first_name or "User"
    )
    added = await vote_repo.add_vote(session_id, callback.from_user.id, choice)
    if not added:
        await callback.answer(get_translated_text("voteban_already_voted", _lang(callback)), show_alert=True)
        return
    await callback.answer(get_translated_text("voteban_vote_recorded", _lang(callback)))
    votes_ban, votes_forgive = await vote_repo.get_counts(session_id)
    bot = callback.bot

    if votes_ban >= VOTEBAN_THRESHOLD:
        try:
            vote_session = await vote_repo.get_session_with_voters(session_id)
            if vote_session is None:
                return
            target_mention = _user_mention_from_model(vote_session.target_user)
            voters_ban = (
                ", ".join(_user_mention_from_model(v.voter) for v in vote_session.votes if v.choice == "ban") or "—"
            )
            await bot.ban_chat_member(
                chat_id=chat_id,
                user_id=vote_session.target_user_id,
                until_date=datetime.now(timezone.utc) + timedelta(seconds=CAPTCHA_TIMEOUT_SECONDS),
            )
            await bot.send_message(
                chat_id=chat_id,
                text=get_translated_text(
                    "voteban_banned",
                    TARGET=target_mention,
                    VOTES_FOR=votes_ban,
                    VOTERS_BAN=voters_ban,
                ),
            )
            try:
                await bot.delete_message(chat_id=chat_id, message_id=msg_id)
            except Exception:
                pass
            await vote_repo.set_status(session_id, "banned")
            await vote_repo.delete_session(session_id)
        except Exception as e:
            logger.exception("Vote ban failed: %s", e)
        return

    if votes_forgive >= VOTEBAN_FORGIVE_THRESHOLD:
        try:
            vote_session = await vote_repo.get_session_with_voters(session_id)
            if vote_session is None:
                return
            target_mention = _user_mention_from_model(vote_session.target_user)
            voters_forgive = (
                ", ".join(_user_mention_from_model(v.voter) for v in vote_session.votes if v.choice == "forgive") or "—"
            )
            await bot.send_message(
                chat_id=chat_id,
                text=get_translated_text(
                    "voteban_forgiven",
                    TARGET=target_mention,
                    VOTES_AGAINST=votes_forgive,
                    VOTERS_FORGIVE=voters_forgive,
                ),
            )
            try:
                await bot.delete_message(chat_id=chat_id, message_id=msg_id)
            except Exception:
                pass
            await vote_repo.set_status(session_id, "forgiven")
            await vote_repo.delete_session(session_id)
        except Exception as e:
            logger.exception("Vote forgive failed: %s", e)
        return

    # Update vote message with new counts
    try:
        keyboard = _vote_keyboard(session_id, votes_ban, votes_forgive)
        await bot.edit_message_reply_markup(
            chat_id=chat_id,
            message_id=msg_id,
            reply_markup=keyboard,
        )
    except Exception as e:
        logger.warning("Failed to update vote message: %s", e)


@router.callback_query()
async def handle_unknown_callback(callback: CallbackQuery, session: AsyncSession) -> None:
    """Fallback for unknown callback data."""
    await callback.answer(get_translated_text("unknown_action"), show_alert=False)
