"""FastAPI application entrypoint (webhook server and health checks)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.webhook import router as webhook_router
from app.bot.bootstrap import create_bot, create_dispatcher
from app.core.logging import configure_logging
from app.db.engine import async_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init bot, dispatcher, webhook. Shutdown: cleanup."""
    import logging

    log = logging.getLogger(__name__)
    configure_logging()

    bot = create_bot()
    dp = create_dispatcher(async_session_factory)
    app.state.bot = bot
    app.state.dispatcher = dp

    log.info("FastAPI application started. Bot instances initialized.")

    yield

    log.info("FastAPI application shutting down...")
    await bot.session.close()


app = FastAPI(
    title="Zerde Traditional Bot",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(webhook_router)
