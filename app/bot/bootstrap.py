"""Create aiogram Bot and Dispatcher for webhook processing."""

from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.bot.middleware import DbSessionMiddleware
from app.bot.routers import callbacks_router, commands_router, members_router
from app.core.config import get_settings


def create_bot() -> Bot:
    """Build Bot instance from settings."""
    settings = get_settings()
    return Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def create_dispatcher(
    session_factory: async_sessionmaker[AsyncSession],
) -> Dispatcher:
    """Build Dispatcher with DB middleware and all routers."""
    dp = Dispatcher()
    dp.update.middleware(DbSessionMiddleware(session_factory))
    dp.include_router(commands_router)
    dp.include_router(members_router)
    dp.include_router(callbacks_router)
    return dp
