"""AI Assistant RAG Chat & Saved Conversation History endpoints."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from app.api.deps import get_current_user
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

router = APIRouter(tags=["AI Assistant & Conversations"])


@router.post("/chat/ask", response_model=ChatAskResponse)
def ask_pharmarag_assistant(
    payload: ChatAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatAskResponse:
    return execute_rag_chat(db=db, user_id=current_user.id, payload=payload)


@router.get("/conversations", response_model=List[ConversationSummaryResponse])
def list_user_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ConversationSummaryResponse]:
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationDetailResponse:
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
