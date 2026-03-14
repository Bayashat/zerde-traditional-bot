"""SQLAlchemy declarative base and metadata for Alembic and models."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from sqlalchemy import func
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all ORM models. Used by Alembic for metadata."""

    pass


CreatedTime = Annotated[datetime, mapped_column(server_default=func.now(), nullable=False)]

UpdatedTime = Annotated[datetime, mapped_column(server_default=func.now(), onupdate=func.now(), nullable=False)]
