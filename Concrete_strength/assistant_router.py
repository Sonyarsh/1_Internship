"""FastAPI-роутер для вызова AI-ассистента с фронтенда на React."""

from __future__ import annotations

import asyncio
import logging
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ai_assistant import LabAssistant, build_orders_context_for_user
from database import get_session
from deps import ALGORITHM, SECRET_KEY
from user_model import User

router = APIRouter()
logger = logging.getLogger(__name__)

_optional_bearer = HTTPBearer(auto_error=False)
_assistant: LabAssistant | None = None
MAX_WEB_MESSAGES = 12


def _get_assistant() -> LabAssistant:
    global _assistant
    if _assistant is None:
        _assistant = LabAssistant()
    return _assistant


def _optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_optional_bearer),
    db: Session = Depends(get_session),
) -> User | None:
    """Возвращает User по JWT или None, если пользователь не авторизован."""
    if credentials is None:
        return None
    try:
        token = credentials.credentials.strip()
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"verify_sub": False},
        )
        user_id = int(payload["sub"])
        return db.query(User).filter(User.id == user_id).first()
    except Exception:  # noqa: BLE001 — гостевой режим без ошибки 401
        return None


class ChatMessageItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class AssistantChatRequest(BaseModel):
    messages: list[ChatMessageItem] = Field(..., min_length=1, max_length=50)


class AssistantChatResponse(BaseModel):
    reply: str


@router.post("/chat", response_model=AssistantChatResponse)
async def assistant_chat(
    payload: AssistantChatRequest,
    current_user: User | None = Depends(_optional_current_user),
):
    """
    Веб-чат с AI-ассистентом (доступен гостям, клиентам и администраторам).
    """
    trimmed_messages = [
        {"role": m.role, "content": m.content.strip()}
        for m in payload.messages[-MAX_WEB_MESSAGES:]
        if m.content.strip()
    ]
    if not trimmed_messages:
        raise HTTPException(status_code=400, detail="Пустое сообщение")

    try:
        assistant = _get_assistant()
        extra_context = await asyncio.to_thread(
            build_orders_context_for_user,
            current_user,
        )
        reply = await asyncio.to_thread(
            assistant.chat_messages,
            trimmed_messages,
            extra_context=extra_context,
            max_history=MAX_WEB_MESSAGES,
        )
        return AssistantChatResponse(reply=reply)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception(
            "Ошибка AI-ассистента (user_id=%s)",
            current_user.id if current_user else None,
        )
        raise HTTPException(
            status_code=502,
            detail="Не удалось получить ответ от AI-ассистента",
        ) from exc
