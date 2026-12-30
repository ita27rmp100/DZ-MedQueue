"""User persistence queries (no commit: the service owns the transaction)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User


def get_by_id(session: Session, user_id: uuid.UUID) -> User | None:
    return session.get(User, user_id)


def get_by_email_lower(session: Session, email: str) -> User | None:
    normalized = email.strip().lower()
    return session.scalar(select(User).where(func.lower(User.email) == normalized))


def add(session: Session, user: User) -> User:
    session.add(user)
    return user
