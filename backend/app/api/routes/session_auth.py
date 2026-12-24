"""Dual JWT + X-Session-ID session resolver for isolated user & guest sessions on MediRAG routes."""

import hashlib
from typing import Optional, Tuple
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme
from app.core.database import get_db
from app.core.security import decode_access_token, hash_password
from app.models.entities import User

_GUEST_HASH_CACHE: Optional[str] = None


def _get_guest_password_hash() -> str:
    global _GUEST_HASH_CACHE
    if _GUEST_HASH_CACHE is None:
        _GUEST_HASH_CACHE = hash_password("MediRAG-Ephemeral-Session-2026!")
    return _GUEST_HASH_CACHE


def resolve_caller_context(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Tuple[User, Optional[str], bool]:
    """
    Resolve `(user, session_id, is_jwt_authenticated)`:
    - If a Bearer token is supplied, strictly validate it (401 if invalid/inactive) and return the authenticated User.
    - If no Bearer token is supplied, isolate the caller by `X-Session-ID` header into a dedicated session user
      so anonymous `/api/chat`, `/api/documents/upload`, and `/api/documents/{id}/query` calls work cleanly
      while remaining strictly isolated per browser session.
    """
    raw_sid = (request.headers.get("X-Session-ID") or request.headers.get("x-session-id") or "").strip()
    session_id: Optional[str] = raw_sid[:120] if raw_sid else None

    if credentials is not None and credentials.credentials:
        payload = decode_access_token(credentials.credentials)
        if payload is None or "sub" not in payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user = db.query(User).filter(User.id == payload["sub"]).first()
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is inactive or no longer exists.",
            )
        return user, session_id, True

    # Guest / session-scoped caller (no Bearer header provided)
    sid_tag = hashlib.sha256((session_id or "default-public-session").encode("utf-8")).hexdigest()[:16]
    guest_email = f"session-{sid_tag}@medirag.local"
    guest_user = db.query(User).filter(User.email == guest_email).first()
    if guest_user is None:
        guest_user = User(
            email=guest_email,
            hashed_password=_get_guest_password_hash(),
            full_name=f"MediRAG Session ({sid_tag[:6]})",
            role="user",
            preferred_language="fr",
            is_active=True,
        )
        db.add(guest_user)
        db.commit()
        db.refresh(guest_user)

    return guest_user, session_id, False
