"""Repository for vote-to-ban sessions using normalized VoteSession and Vote."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.core import Chat, User
from app.db.models.voteban import Vote, VoteSession


class VoteRepository:
    """Vote session CRUD by session_id; counts via aggregation; voter lists via relationships."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ensure_chat(self, chat_id: int, title: str | None = None) -> None:
        """Ensure chat exists before creating vote session (FK safety)."""
        stmt = (
            insert(Chat)
            .values(chat_id=chat_id, title=title, total_joins=0)
            .on_conflict_do_nothing(index_elements=["chat_id"])
        )
        await self._session.execute(stmt)

    async def ensure_user(self, user_id: int, username: str | None, first_name: str) -> None:
        """Upsert user by Telegram user_id."""

        stmt = (
            insert(User)
            .values(user_id=user_id, username=username, first_name=first_name or "User")
            .on_conflict_do_update(
                index_elements=["user_id"],
                set_={"username": username, "first_name": first_name or "User"},
            )
        )
        await self._session.execute(stmt)

    async def create_session(
        self,
        chat_id: int,
        target_user_id: int,
        initiator_user_id: int,
        poll_message_id: int,
        target_message_id: int | None = None,
    ) -> VoteSession:
        """Create VoteSession and first Vote(choice='ban') for initiator; returns session with id."""
        session_entity = VoteSession(
            chat_id=chat_id,
            target_user_id=target_user_id,
            initiator_user_id=initiator_user_id,
            poll_message_id=poll_message_id,
            target_message_id=target_message_id,
            status="active",
        )
        self._session.add(session_entity)
        await self._session.flush()
        vote_entity = Vote(
            session_id=session_entity.id,
            voter_user_id=initiator_user_id,
            choice="ban",
        )
        self._session.add(vote_entity)
        await self._session.flush()
        return session_entity

    async def get_session_with_voters(self, session_id: int) -> VoteSession | None:
        """Load VoteSession by id with votes and voter User loaded for mentions."""
        result = await self._session.execute(
            select(VoteSession)
            .where(VoteSession.id == session_id)
            .options(
                selectinload(VoteSession.votes).selectinload(Vote.voter),
                selectinload(VoteSession.initiator_user),
                selectinload(VoteSession.target_user),
            )
        )
        return result.scalar_one_or_none()

    async def get_counts(self, session_id: int) -> tuple[int, int]:
        """Return (votes_ban, votes_forgive) for the session."""
        ban_result = await self._session.execute(
            select(func.count())
            .select_from(Vote)
            .where(
                Vote.session_id == session_id,
                Vote.choice == "ban",
            )
        )
        forgive_result = await self._session.execute(
            select(func.count())
            .select_from(Vote)
            .where(
                Vote.session_id == session_id,
                Vote.choice == "forgive",
            )
        )
        return (ban_result.scalar() or 0, forgive_result.scalar() or 0)

    async def add_vote(self, session_id: int, voter_user_id: int, choice: str) -> bool:
        """Add a vote; returns False if already voted (idempotent)."""
        existing = await self._session.execute(
            select(Vote).where(
                Vote.session_id == session_id,
                Vote.voter_user_id == voter_user_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            return False
        self._session.add(Vote(session_id=session_id, voter_user_id=voter_user_id, choice=choice))
        await self._session.flush()
        return True

    async def set_status(self, session_id: int, status: str) -> None:
        """Set session status to 'banned' or 'forgiven'."""
        result = await self._session.execute(select(VoteSession).where(VoteSession.id == session_id))
        row = result.scalar_one_or_none()
        if row:
            row.status = status

    async def delete_session(self, session_id: int) -> None:
        """Delete vote session (cascade deletes votes)."""
        await self._session.execute(delete(VoteSession).where(VoteSession.id == session_id))
        await self._session.flush()
