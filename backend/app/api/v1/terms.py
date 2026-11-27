"""RegIntel Finance - Module 3 Terms Knowledge Base & Example Engine API (M3.7).

Mounts:
- GET /v1/terms (search and list approved terms)
- GET /v1/terms/{term_id} (full approved term detail with pedagogical fields)
- POST /v1/terms/example (deterministic ExampleCard with pure Decimal arithmetic)
- GET /v1/terms/{term_id}/example-options (real stock options + synthetic default)
- POST /v1/terms/explain (backward-compatible deterministic context resolver)
"""

from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.models.glossary import (
    GlossaryCategory,
    GlossaryDifficulty,
    GlossaryStatus,
)
from app.schemas.chat import (
    ChatFeedbackRequest,
    ChatRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionRenameRequest,
    ChatSessionResponse,
)
from app.schemas.glossary import GlossarySearchResult, GlossaryTermResponse
from app.schemas.terms import (
    ExampleCard,
    ExampleOption,
    TermExampleRequest,
    TermExplainRequest,
    TermExplainResponse,
)
from app.services.m3_learning.chatbot_service import ChatbotService
from app.services.m3_learning.context_resolver import ContextResolverService
from app.services.m3_learning.example_engine import ExampleEngine
from app.services.m3_learning.glossary_service import GlossaryService
from app.api.deps_auth import AIUser, CurrentUser, public

router = APIRouter(prefix="/terms", tags=["terms"])


@router.get("", response_model=ResponseEnvelope[list[GlossarySearchResult]], status_code=status.HTTP_200_OK, dependencies=[Depends(public)])
def list_terms(
    query: Annotated[str | None, Query(description="Search term, alias, or keyword")] = None,
    category: Annotated[GlossaryCategory | None, Query(description="Filter by category")] = None,
    difficulty: Annotated[GlossaryDifficulty | None, Query(description="Filter by difficulty")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Max results")] = 50,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[GlossarySearchResult]]:
    """Lists and searches approved glossary terms for learners."""
    results = GlossaryService.search_terms(
        session=db,
        query=query,
        category=category,
        difficulty=difficulty,
        approved_only=True,
        limit=limit,
    )
    return ok_response(data=results)


@router.post("/chat", response_model=ResponseEnvelope[ChatResponse], status_code=status.HTTP_200_OK)
async def chat_with_assistant(
    request: ChatRequest,
    user: AIUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[ChatResponse]:
    """Conversational assistant explaining financial terms with grounded real-stock examples."""
    request = request.model_copy(update={"user_id": user.user_id, "owner_user_id": user.user_id})
    response = await ChatbotService.chat(session=db, request=request)
    return ok_response(data=response)


@router.get("/chat/sessions", response_model=ResponseEnvelope[list[ChatSessionResponse]], status_code=status.HTTP_200_OK)
def list_chat_sessions(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[ChatSessionResponse]]:
    """Lists past conversation sessions for a user."""
    sessions = ChatbotService.list_user_sessions(session=db, user_id=user.user_id)
    return ok_response(data=sessions)


@router.get("/chat/sessions/{session_id}", response_model=ResponseEnvelope[ChatSessionDetail], status_code=status.HTTP_200_OK)
def get_chat_session(
    session_id: str,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[ChatSessionDetail]:
    """Retrieves full conversation history and structured messages for a session."""
    session_detail = ChatbotService.get_session_detail(session=db, session_id=session_id, user_id=user.user_id)
    if not session_detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return ok_response(data=session_detail)


@router.delete("/chat/sessions/{session_id}", response_model=ResponseEnvelope[dict], status_code=status.HTTP_200_OK)
def delete_chat_session(
    session_id: str,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[dict]:
    """Deletes a single chat session and cascades to its messages."""
    success = ChatbotService.delete_session(session=db, session_id=session_id, user_id=user.user_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return ok_response(data={"deleted": True, "session_id": session_id})


@router.patch("/chat/sessions/{session_id}", response_model=ResponseEnvelope[dict], status_code=status.HTTP_200_OK)
def rename_chat_session(
    session_id: str,
    payload: ChatSessionRenameRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[dict]:
    """Renames an existing chat session."""
    success = ChatbotService.rename_session(
        session=db, session_id=session_id, new_title=payload.title, user_id=user.user_id
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat session '{session_id}' not found",
        )
    return ok_response(data={"renamed": True, "session_id": session_id, "title": payload.title})


@router.post("/chat/messages/{message_id}/feedback", response_model=ResponseEnvelope[dict], status_code=status.HTTP_200_OK)
def submit_chat_feedback(
    message_id: str,
    payload: ChatFeedbackRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[dict]:
    """Records helpful / not helpful rating for an assistant message."""
    success = ChatbotService.record_feedback(
        session=db, message_id=message_id, helpful=payload.helpful, comment=payload.comment,
        user_id=user.user_id,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Chat message '{message_id}' not found",
        )
    return ok_response(data={"recorded": True, "message_id": message_id, "helpful": payload.helpful})



@router.delete("/chat/sessions", response_model=ResponseEnvelope[dict], status_code=status.HTTP_200_OK)
def delete_all_chat_sessions(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[dict]:
    """Deletes all chat sessions belonging to a user."""
    count = ChatbotService.delete_user_sessions(session=db, user_id=user.user_id)
    return ok_response(data={"deleted_count": count})


@router.get("/{term_id}", response_model=ResponseEnvelope[GlossaryTermResponse], status_code=status.HTTP_200_OK, dependencies=[Depends(public)])
def get_term_detail(
    term_id: str,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[GlossaryTermResponse]:
    """Retrieves full pedagogical details for an approved term. Returns 404 for DRAFT terms."""
    term = GlossaryService.get_term(
        session=db,
        term_id_or_alias=term_id,
        approved_only=True,
    )
    if not term:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Glossary term '{term_id}' not found or not yet approved for learners",
        )
    return ok_response(data=term)


@router.post("/example", response_model=ResponseEnvelope[ExampleCard], status_code=status.HTTP_200_OK, dependencies=[Depends(public)])
def get_worked_example(
    request: TermExampleRequest,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[ExampleCard]:
    """Generates a deterministic ExampleCard with pure Decimal arithmetic, quality rules, and trends."""
    example_card = ExampleEngine.build_example(
        session=db,
        term_id=request.term_id,
        instrument_id=request.instrument_id,
        level=request.level,
    )
    return ok_response(data=example_card)


@router.get("/{term_id}/example-options", response_model=ResponseEnvelope[list[ExampleOption]], status_code=status.HTTP_200_OK, dependencies=[Depends(public)])
def get_example_options_for_term(
    term_id: str,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[list[ExampleOption]]:
    """Returns available company options for worked examples (preferring M1 verified) + synthetic option."""
    options = ExampleEngine.get_example_options(
        session=db,
        term_id=term_id,
    )
    return ok_response(data=options)


@router.post("/explain", response_model=ResponseEnvelope[TermExplainResponse], status_code=status.HTTP_200_OK)
async def explain_term_in_context(
    request: TermExplainRequest,
    user: AIUser,
    db: Annotated[Session, Depends(get_sync_db)] = None,
) -> ResponseEnvelope[TermExplainResponse]:
    """Generates deterministic, evidence-grounded explanation and reproducible worked example."""
    response = await ContextResolverService.explain_term_async(
        session=db,
        request=request,
    )
    return ok_response(data=response)
