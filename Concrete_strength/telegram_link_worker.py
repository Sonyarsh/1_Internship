"""
Автоматическая привязка Telegram chat_id через Deep Link:
- Генерация временных токенов и Deep Link (https://t.me/<bot_username>?start=<token>)
- Лёгкий фоновый polling-воркер (getUpdates) строго по TELEGRAM_LAB_BOT_TOKEN
- Роутер /users/me/telegram-link (POST — создать ссылку, DELETE — отвязать)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from auth_schemas import UserResponse
from database import SessionLocal, get_session
from deps import get_current_user
from user_model import User

load_dotenv(Path(__file__).resolve().parent / ".env")

logger = logging.getLogger(__name__)

TELEGRAM_LAB_BOT_TOKEN: str = os.getenv("TELEGRAM_LAB_BOT_TOKEN", "").strip()
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()

LINK_TOKEN_TTL_SECONDS = 600  # 10 минут

# token -> (user_id, expires_at_monotonic)
_pending_tokens: dict[str, tuple[int, float]] = {}
# bot_token -> bot_username
_bot_username_cache: dict[str, str] = {}

router = APIRouter()


class TelegramLinkResponse(BaseModel):
    url: str
    expires_in: int = LINK_TOKEN_TTL_SECONDS


# ---------------------------------------------------------------------------
# Временные токены привязки
# ---------------------------------------------------------------------------

def _purge_expired_tokens() -> None:
    now = time.monotonic()
    expired = [tok for tok, (_, exp) in _pending_tokens.items() if exp <= now]
    for tok in expired:
        _pending_tokens.pop(tok, None)


def generate_link_token(user_id: int) -> str:
    """Создаёт одноразовый токен привязки для user_id."""
    _purge_expired_tokens()
    token = secrets.token_urlsafe(24)
    _pending_tokens[token] = (user_id, time.monotonic() + LINK_TOKEN_TTL_SECONDS)
    return token


def consume_link_token(token: str) -> int | None:
    """Проверяет и забирает user_id по токену; возвращает None если токен недействителен."""
    _purge_expired_tokens()
    entry = _pending_tokens.pop(token, None)
    if entry is None:
        return None
    user_id, expires_at = entry
    if time.monotonic() > expires_at:
        return None
    return user_id


# ---------------------------------------------------------------------------
# Telegram Bot API helpers (через стандартный urllib.request)
# ---------------------------------------------------------------------------

def _tg_api_call(bot_token: str, method: str, params: dict | None = None, timeout: int = 15) -> dict:
    url = f"https://api.telegram.org/bot{bot_token}/{method}"
    if params is not None:
        data = json.dumps(params).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
    else:
        req = urllib.request.Request(url, method="GET")

    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_bot_username(bot_token: str) -> str:
    cached = _bot_username_cache.get(bot_token)
    if cached:
        return cached
    data = _tg_api_call(bot_token, "getMe", timeout=10)
    if not data.get("ok") or not data.get("result", {}).get("username"):
        raise RuntimeError(f"Telegram getMe не вернул username: {data}")
    username = data["result"]["username"]
    _bot_username_cache[bot_token] = username
    return username


def _send_tg_message(bot_token: str, chat_id: int, text: str) -> None:
    try:
        _tg_api_call(
            bot_token,
            "sendMessage",
            {"chat_id": chat_id, "text": text},
            timeout=10,
        )
    except Exception:
        logger.exception("Не удалось отправить ответ в Telegram chat_id=%s", chat_id)


def _bind_telegram_chat_to_user(user_id: int, chat_id: int) -> bool:
    """Сохраняет chat_id в users.telegram_id для указанного user_id."""
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            return False

        # Если этот chat_id ранее был привязан к другому аккаунту — отвязываем
        prev = db.query(User).filter(User.telegram_id == chat_id).first()
        if prev is not None and prev.id != user.id:
            prev.telegram_id = None
            db.flush()

        user.telegram_id = chat_id
        db.commit()
        return True
    except Exception:
        db.rollback()
        logger.exception("Ошибка сохранения telegram_id=%s для user_id=%s", chat_id, user_id)
        return False
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Эндпоинты для личного кабинета
# ---------------------------------------------------------------------------

@router.post(
    "/me/telegram-link",
    response_model=TelegramLinkResponse,
    summary="Сгенерировать Deep Link для привязки Telegram",
)
async def create_telegram_link(current_user: User = Depends(get_current_user)):
    bot_token = TELEGRAM_LAB_BOT_TOKEN or TELEGRAM_BOT_TOKEN
    if not bot_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Бот уведомлений не настроен (TELEGRAM_LAB_BOT_TOKEN не задан).",
        )

    try:
        username = await asyncio.to_thread(_get_bot_username, bot_token)
    except Exception as exc:
        logger.exception("Ошибка запроса getMe к Telegram API")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Не удалось получить данные Telegram-бота. Попробуйте позже.",
        ) from exc

    token = generate_link_token(current_user.id)
    url = f"https://t.me/{username}?start={urllib.parse.quote(token)}"
    return TelegramLinkResponse(url=url, expires_in=LINK_TOKEN_TTL_SECONDS)


@router.delete(
    "/me/telegram-link",
    response_model=UserResponse,
    summary="Отвязать Telegram от текущего пользователя",
)
def unlink_telegram(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    current_user.telegram_id = None
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user


# ---------------------------------------------------------------------------
# Фоновый polling-воркер (строго только по TELEGRAM_LAB_BOT_TOKEN!)
# ---------------------------------------------------------------------------

def _process_update(bot_token: str, update: dict) -> None:
    message = update.get("message")
    if not isinstance(message, dict):
        return

    text = (message.get("text") or "").strip()
    chat_id = (message.get("chat") or {}).get("id")
    if not chat_id or not text.startswith("/start"):
        return

    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        _send_tg_message(
            bot_token,
            chat_id,
            "Здравствуйте! Чтобы привязать этот чат к вашему профилю, "
            "нажмите «Подключить Telegram» в личном кабинете на сайте.",
        )
        return

    link_token = parts[1].strip()
    user_id = consume_link_token(link_token)
    if user_id is None:
        _send_tg_message(
            bot_token,
            chat_id,
            "Ссылка для привязки устарела или уже использована. "
            "Пожалуйста, сгенерируйте новую в личном кабинете на сайте.",
        )
        return

    if _bind_telegram_chat_to_user(user_id, int(chat_id)):
        _send_tg_message(bot_token, chat_id, "Аккаунт успешно привязан")
    else:
        _send_tg_message(
            bot_token,
            chat_id,
            "Не удалось привязать аккаунт. Попробуйте ещё раз позже.",
        )


async def run_telegram_link_polling() -> None:
    """
    Лёгкий фоновый polling-воркер для обработки /start <token>.
    Запускается СТРОГО только если явно задан TELEGRAM_LAB_BOT_TOKEN.
    """
    if not TELEGRAM_LAB_BOT_TOKEN:
        logger.info(
            "TELEGRAM_LAB_BOT_TOKEN не задан — фоновый polling привязки Telegram отключён."
        )
        return

    logger.info("Запущен фоновый polling-воркер привязки Telegram (TELEGRAM_LAB_BOT_TOKEN).")
    offset = 0

    while True:
        try:
            data = await asyncio.to_thread(
                _tg_api_call,
                TELEGRAM_LAB_BOT_TOKEN,
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": ["message"],
                },
                35,
            )
            if data.get("ok"):
                for upd in data.get("result", []):
                    upd_id = upd.get("update_id")
                    if isinstance(upd_id, int):
                        offset = max(offset, upd_id + 1)
                    await asyncio.to_thread(_process_update, TELEGRAM_LAB_BOT_TOKEN, upd)
            else:
                logger.warning("Telegram getUpdates вернул ok=False: %s", data)
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            logger.info("Фоновый polling-воркер привязки Telegram остановлен.")
            raise
        except urllib.error.HTTPError as exc:
            logger.warning("HTTP-ошибка Telegram getUpdates (%s): %s", exc.code, exc.reason)
            await asyncio.sleep(5)
        except Exception:
            logger.exception("Ошибка в фоновом polling-воркере Telegram")
            await asyncio.sleep(5)
