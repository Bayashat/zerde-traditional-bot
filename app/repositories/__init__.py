"""Data access layer (repositories)."""

from app.repositories.captcha_repository import CaptchaRepository
from app.repositories.stats_repository import StatsRepository
from app.repositories.vote_repository import VoteRepository

__all__ = ["CaptchaRepository", "StatsRepository", "VoteRepository"]
