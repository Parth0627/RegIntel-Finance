"""Owner scoping inside every ORM query for per-user data (AUTH-5).

A request that serves one user's data marks its database session with that user's id
(`session.info["owner_user_id"]`, set by the OwnedDb dependency in app/api/deps_auth.py).
From then on every ORM SELECT, UPDATE and DELETE on an owned model gets
`owner_user_id = <that user>` added to its WHERE clause, including relationship loads and
queries made deep inside services. Another user's row is therefore simply not found.

Sessions without the mark (admin routes, scripts, background jobs) are not filtered.
"""

from __future__ import annotations

from sqlalchemy import event
from sqlalchemy.orm import ORMExecuteState, Session, with_loader_criteria

from app.models.chat import ChatMessage, ChatSession
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    SessionDebrief,
)

OWNER_KEY = "owner_user_id"

OWNED_MODELS = (
    Portfolio,
    Order,
    LedgerEntry,
    Holding,
    OrderDecisionSnapshot,
    SessionDebrief,
    ChatSession,
    ChatMessage,
)


@event.listens_for(Session, "do_orm_execute")
def _scope_to_owner(state: ORMExecuteState) -> None:
    owner = state.session.info.get(OWNER_KEY)
    if not owner:
        return
    if not (state.is_select or state.is_update or state.is_delete):
        return
    state.statement = state.statement.options(
        *(
            with_loader_criteria(model, lambda cls: cls.owner_user_id == owner, include_aliases=True)
            for model in OWNED_MODELS
        )
    )


def scope_session(session: Session, user_id: str) -> Session:
    """Limit every later ORM query on this session to rows owned by user_id."""
    session.info[OWNER_KEY] = user_id
    return session
