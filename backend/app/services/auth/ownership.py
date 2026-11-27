"""Ownership of per-user data (AUTH-5).

Every per-user row carries owner_user_id. Reads filter on it inside the query, so a row owned
by someone else is simply not found (404), never "forbidden".
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.chat import ChatMessage, ChatSession
from app.models.portfolio import (
    Holding,
    LedgerEntry,
    Order,
    OrderDecisionSnapshot,
    Portfolio,
    SessionDebrief,
)

PORTFOLIO_CHILDREN = (Order, LedgerEntry, Holding, OrderDecisionSnapshot, SessionDebrief)

# Every table that holds per-user data, with its owner column (account deletion and tests use it)
OWNED_TABLES: dict[str, str] = {
    "portfolio": "owner_user_id",
    "order": "owner_user_id",
    "ledger_entry": "owner_user_id",
    "holding": "owner_user_id",
    "order_decision_snapshot": "owner_user_id",
    "session_debrief": "owner_user_id",
    "chat_session": "owner_user_id",
    "chat_message": "owner_user_id",
    "ingestion_request": "requested_by_user_id",
}


def assign_portfolios(session: Session, owner_session_id: str, user_id: str) -> dict[str, int]:
    """Give unowned portfolios with this legacy session id, and all their rows, to a user.

    Only rows with no owner change; the append-only tables allow exactly this one update.
    """
    ids = list(
        session.scalars(
            select(Portfolio.portfolio_id).where(
                Portfolio.owner_session_id == owner_session_id, Portfolio.owner_user_id.is_(None)
            )
        )
    )
    counts = {"portfolio": 0}
    if not ids:
        return counts
    counts["portfolio"] = session.execute(
        update(Portfolio)
        .where(Portfolio.portfolio_id.in_(ids), Portfolio.owner_user_id.is_(None))
        .values(owner_user_id=user_id)
        .execution_options(synchronize_session=False)
    ).rowcount
    for model in PORTFOLIO_CHILDREN:
        counts[model.__tablename__] = session.execute(
            update(model)
            .where(model.portfolio_id.in_(ids), model.owner_user_id.is_(None))
            .values(owner_user_id=user_id)
            .execution_options(synchronize_session=False)
        ).rowcount
    return counts


def assign_chat_sessions(session: Session, legacy_user_id: str, user_id: str) -> dict[str, int]:
    """Give unowned chat sessions recorded under a legacy user id, and their messages, to a user."""
    ids = list(
        session.scalars(
            select(ChatSession.id).where(
                ChatSession.user_id == legacy_user_id, ChatSession.owner_user_id.is_(None)
            )
        )
    )
    if not ids:
        return {"chat_session": 0, "chat_message": 0}
    return {
        "chat_session": session.execute(
            update(ChatSession)
            .where(ChatSession.id.in_(ids))
            .values(owner_user_id=user_id, user_id=user_id)
            .execution_options(synchronize_session=False)
        ).rowcount,
        "chat_message": session.execute(
            update(ChatMessage)
            .where(ChatMessage.session_id.in_(ids), ChatMessage.owner_user_id.is_(None))
            .values(owner_user_id=user_id)
            .execution_options(synchronize_session=False)
        ).rowcount,
    }
