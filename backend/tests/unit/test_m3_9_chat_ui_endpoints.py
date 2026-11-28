"""RegIntel Finance - Module 3.9 Chat UI & Admin Capability Tests.

Verifies:
1. Chat session renaming (rename_session).
2. Chat message feedback submission (record_feedback).
3. Admin feedback review listing (list_feedback).
4. Admin chatbot telemetry, cache hit rates and caps (get_usage_and_caps).
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.chat import ChatMessage, ChatSession
from app.schemas.chat import ChatBlock, ChatMode
from app.services.m3_learning.chatbot_service import ChatbotService


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_rename_session(db_session: Session):
    """Verifies that an existing session can be renamed."""
    s = ChatSession(id="sess-rename-1", user_id="learner_1", owner_user_id="learner_1", title="Original Title")
    db_session.add(s)
    db_session.commit()

    success = ChatbotService.rename_session(
        session=db_session,
        session_id="sess-rename-1",
        new_title="Updated Pedagogical Analysis",
        user_id="learner_1",
    )
    assert success is True

    refreshed = db_session.get(ChatSession, "sess-rename-1")
    assert refreshed.title == "Updated Pedagogical Analysis"


def test_submit_message_feedback(db_session: Session):
    """Verifies feedback recording on an assistant message."""
    s = ChatSession(id="sess-fb-1", user_id="learner_fb", title="Session FB")
    msg = ChatMessage(
        id="msg-fb-1",
        session_id="sess-fb-1",
        role="assistant",
        mode="GROUNDED",
        source_path="groq",
        content_json={"plain_text": "PAT margin definition and calculation."},
    )
    db_session.add(s)
    db_session.add(msg)
    db_session.commit()

    success = ChatbotService.record_feedback(
        session=db_session,
        message_id="msg-fb-1",
        helpful=True,
        comment="Clear analogy and real numbers",
    )
    assert success is True

    refreshed = db_session.get(ChatMessage, "msg-fb-1")
    fb = refreshed.content_json.get("feedback")
    assert fb is not None
    assert fb["helpful"] is True
    assert fb["comment"] == "Clear analogy and real numbers"


def test_admin_feedback_and_usage_endpoints(db_session: Session):
    """Verifies admin feedback review queue and usage telemetry."""
    s = ChatSession(id="sess-admin-1", user_id="learner_admin", title="Session Admin")
    msg1 = ChatMessage(
        id="msg-adm-1",
        session_id="sess-admin-1",
        role="assistant",
        mode="GROUNDED",
        source_path="groq",
        content_json={
            "plain_text": "Debt-to-equity explanation",
            "feedback": {"helpful": False, "comment": "Explanation too fast"},
        },
    )
    db_session.add(s)
    db_session.add(msg1)
    db_session.commit()

    # Feedback list
    fb_items = ChatbotService.list_feedback(session=db_session, limit=50)
    assert len(fb_items) >= 1
    assert any(item["message_id"] == "msg-adm-1" and item["helpful"] is False for item in fb_items)

    # Usage and caps
    usage_data = ChatbotService.get_usage_and_caps(session=db_session)
    assert usage_data["total_sessions"] >= 1
    assert usage_data["total_messages"] >= 1
    assert "caps" in usage_data
    assert "groq_daily_request_cap" in usage_data["caps"]
    assert "chat_per_user_per_hour" in usage_data["caps"]
