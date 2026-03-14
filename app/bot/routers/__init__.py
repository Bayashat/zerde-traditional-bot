"""Aiogram routers for commands, members, callbacks."""

from app.bot.routers.callbacks import router as callbacks_router
from app.bot.routers.commands import router as commands_router
from app.bot.routers.members import router as members_router

__all__ = ["commands_router", "members_router", "callbacks_router"]
