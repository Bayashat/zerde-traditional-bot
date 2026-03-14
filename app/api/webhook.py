"""Telegram webhook endpoint: receive updates and dispatch to aiogram."""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot, Dispatcher
from fastapi import APIRouter, Request, Response

from app.core.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter()
SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"


@router.post("/webhook")
async def webhook(request: Request) -> Response:
    """Accept Telegram updates; validate secret and feed to dispatcher."""
    settings = get_settings()
    if settings.webhook_secret:
        secret = request.headers.get(SECRET_HEADER)
        if secret != settings.webhook_secret:
            logger.warning("Webhook request with missing or invalid secret")
            return Response(status_code=403)
    try:
        body: dict[str, Any] = await request.json()
    except Exception as e:
        logger.warning("Invalid webhook body: %s", e)
        return Response(status_code=400)
    bot: Bot = request.app.state.bot
    dp: Dispatcher = request.app.state.dispatcher
    try:
        await dp.feed_webhook_update(bot, body)
    except Exception as e:
        logger.exception("Error processing webhook update: %s", e)
        return Response(status_code=500)
    return Response(status_code=200)
