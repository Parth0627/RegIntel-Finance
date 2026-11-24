"""Filing Q&A (Graph-Augmented RAG) Endpoints (M2.5)."""

from typing import Annotated
from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core.envelope import ResponseEnvelope, ok_response
from app.db.session import get_sync_db
from app.schemas.chat import (
    ChatQueryRequest,
    ChatQueryResponseData,
)
from app.services.m2_rag.qa_service import FilingQAService

router = APIRouter(prefix="/chat", tags=["chat"])
qa_service = FilingQAService()


@router.post("/query", response_model=ResponseEnvelope[ChatQueryResponseData])
async def query_filings(
    req: ChatQueryRequest,
    db: Annotated[Session, Depends(get_sync_db)],
    x_user_id: Annotated[str | None, Header(alias="X-User-ID")] = None,
) -> ResponseEnvelope[ChatQueryResponseData]:
    """Answers questions on covered SEBI filings using Graph-Augmented RAG and verified facts."""
    user_id = x_user_id or "anonymous_user"
    res = await qa_service.execute_query(db, req, user_id=user_id)
    return ok_response(data=res)
