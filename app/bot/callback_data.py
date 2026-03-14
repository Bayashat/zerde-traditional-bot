"""Typed callback-data payloads using aiogram CallbackData."""

from __future__ import annotations

from typing import Literal

from aiogram.filters.callback_data import CallbackData


class VerifyCallbackData(CallbackData, prefix="verify", sep="_"):
    """Payload for CAPTCHA verification button (challenge_id from captcha_challenges)."""

    challenge_id: int


class VoteBanCallbackData(CallbackData, prefix="vb", sep="_"):
    """Payload for vote-to-ban buttons: session_id and choice (ban/forgive)."""

    session_id: int
    choice: Literal["ban", "forgive"]
