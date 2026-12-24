"""MediRAG AI Pharmaceutical Chat (`POST /api/chat` & `/chat/ask`) & Conversation History endpoints."""

from typing import List, Optional, Tuple
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from app.api.routes.session_auth import resolve_caller_context
from app.core.database import get_db
from app.models.entities import Conversation, User
from app.rag.pipeline import execute_rag_chat
from app.schemas.payloads import (
    ChatAskRequest,
    ChatAskResponse,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    MessageResponse,
)

router = APIRouter(tags=["AI Pharmaceutical Chat & Conversations"])


@router.post("/chat", response_model=ChatAskResponse)
@router.post("/chat/ask", response_model=ChatAskResponse)
def ask_medirag_assistant(
    payload: ChatAskRequest,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> ChatAskResponse:
    current_user, session_id, _ = caller
    return execute_rag_chat(
        db=db,
        user_id=current_user.id,
        payload=payload,
        session_id=session_id,
    )


@router.get("/conversations", response_model=List[ConversationSummaryResponse])
def list_user_conversations(
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> List[ConversationSummaryResponse]:
    current_user, _, _ = caller
    conversations = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    results: List[ConversationSummaryResponse] = []
    for conv in conversations:
        last_preview = conv.messages[-1].content[:140] if conv.messages else ""
        results.append(
            ConversationSummaryResponse(
                id=conv.id,
                title=conv.title,
                language=conv.language,
                message_count=len(conv.messages),
                last_message_preview=last_preview,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
            )
        )
    return results


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation_detail(
    conversation_id: str,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
    current_user, _, _ = caller
    conv = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        language=conv.language,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[MessageResponse.model_validate(m) for m in conv.messages],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    caller: Tuple[User, Optional[str], bool] = Depends(resolve_caller_context),
    db: Session = Depends(get_db),
) -> None:
    current_user, _, _ = caller
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
