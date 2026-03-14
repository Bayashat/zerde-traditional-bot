# Zerde Traditional Bot

Telegram bot for the local Kazakh developer community, deployed on AWS EC2. Built with FastAPI (webhook + health), aiogram 3.x, SQLAlchemy 2 (asyncpg), and Alembic.

## Run locally

From the project root with `uv` (or your venv activated):

```bash
uv run uvicorn app.main:app --reload
```

Default host/port: `http://127.0.0.1:8000`.

## Health check

The app exposes a health endpoint for ALB (and local checks):

```bash
curl http://127.0.0.1:8000/health
```

Expected response: `{"status":"ok","version":"1.0.0"}`.

## Environment

Set (e.g. in `.env`):

- `BOT_TOKEN` — Telegram bot token
- `WEBHOOK_SECRET` — Secret for webhook request validation
- `DATABASE_URL` — PostgreSQL URL, e.g. `postgresql+asyncpg://user:pass@localhost/zerde_bot`

## Migrations

```bash
uv run alembic upgrade head
```
