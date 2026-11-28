"""Filing Q&A (Graph-Augmented RAG) Endpoints (M2.5)."""

from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.schemas.chat import (
    ChatQueryRequest,
    ChatQueryResponseData,
)
from app.services.m2_rag.qa_service import FilingQAService
from app.api.deps_auth import ChatUser

router = APIRouter(prefix="/chat", tags=["chat"])
qa_service = FilingQAService()


@router.post("/query", response_model=ResponseEnvelope[ChatQueryResponseData])
async def query_filings(
    req: ChatQueryRequest,
    db: Annotated[Session, Depends(get_sync_db)],
    user: ChatUser,
) -> ResponseEnvelope[ChatQueryResponseData]:
    """Answers questions on covered SEBI filings using Graph-Augmented RAG and verified facts."""
    # The caller comes from the signed access token, never from a client header
    user_id = user.user_id
    res = await qa_service.execute_query(db, req, user_id=user_id)
    return ok_response(data=res)
