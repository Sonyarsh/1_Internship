"""
Telegram-бот строительной лаборатории на aiogram 3.x.

Команды:
- /start               — приветствие и проверка привязки аккаунта
- /reset               — очистка истории диалога
- /link <email|phone>  — привязка telegram_id к записи в таблице users (PostgreSQL)
- любой текст          — консультация через LabAssistant (ai_assistant.py)
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
from google.genai import types

from ai_assistant import LabAssistant
from database import SessionLocal
from user_model import User

# ---------------------------------------------------------------------------
# Конфигурация и логирование
# ---------------------------------------------------------------------------
load_dotenv(Path(__file__).resolve().parent / ".env")

TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
MAX_HISTORY_ITEMS = 20  # 10 пар вопрос-ответ

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("lab_bot")

router = Router()

# Хранилище истории диалогов в памяти: telegram_user_id -> list[types.Content]
_user_histories: dict[int, list[types.Content]] = {}
_assistant: LabAssistant | None = None


def _get_assistant() -> LabAssistant:
    """Ленивая инициализация LabAssistant."""
    global _assistant
    if _assistant is None:
        _assistant = LabAssistant()
    return _assistant


def _normalize_phone(raw: str) -> str:
    """Оставляет только цифры для гибкого сравнения номеров телефонов."""
    return re.sub(r"\D", "", raw)


def _find_user_by_identifier(db, identifier: str) -> User | None:
    """Ищет пользователя по email или телефону в таблице users."""
    cleaned = identifier.strip()
    if "@" in cleaned:
        return db.query(User).filter(User.email.ilike(cleaned)).first()

    target_digits = _normalize_phone(cleaned)
    if not target_digits:
        return None

    # Сравниваем нормализованные номера (учитывая возможные пробелы/скобки в БД)
    candidates = db.query(User).filter(User.phone.isnot(None)).all()
    for user in candidates:
        if user.phone and _normalize_phone(user.phone) == target_digits:
            return user
    return None


# ---------------------------------------------------------------------------
# Обработчики команд
# ---------------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    tg_id = message.from_user.id
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.telegram_id == tg_id).first()
    finally:
        db.close()

    if user:
        status_line = f"✅ Ваш аккаунт привязан: <b>{user.name}</b> ({user.email})."
    else:
        status_line = (
            "🔗 Чтобы проверять статусы своих заявок и готовность протоколов, "
            "привяжите аккаунт командой:\n"
            "<code>/link ваш_email@example.com</code> или <code>/link +375291234567</code>"
        )

    await message.answer(
        "👋 Здравствуйте! Я AI-ассистент строительной лаборатории.\n\n"
        "Я могу подсказать:\n"
        "• цены и перечень услуг (ГОСТ)\n"
        "• правила отбора образцов и сроки испытаний\n"
        "• статус ваших заявок и готовность протоколов\n\n"
        f"{status_line}\n\n"
        "Команды:\n"
        "/link &lt;email или телефон&gt; — привязать профиль\n"
        "/reset — очистить историю диалога",
        parse_mode="HTML",
    )


@router.message(Command("reset"))
async def cmd_reset(message: Message) -> None:
    tg_id = message.from_user.id
    _user_histories.pop(tg_id, None)
    await message.answer("🔄 История диалога очищена. Можете задать новый вопрос.")


@router.message(Command("link"))
async def cmd_link(message: Message, command: CommandObject) -> None:
    tg_id = message.from_user.id
    arg = (command.args or "").strip()

    if not arg:
        await message.answer(
            "Укажите email или телефон, который вы использовали при регистрации на сайте:\n"
            "<code>/link user@example.com</code> или <code>/link +375291234567</code>",
            parse_mode="HTML",
        )
        return

    db = SessionLocal()
    try:
        target_user = _find_user_by_identifier(db, arg)
        if target_user is None:
            await message.answer(
                "❌ Пользователь с таким email или телефоном не найден в базе.\n"
                "Проверьте правильность данных или сначала зарегистрируйтесь на сайте."
            )
            return

        if target_user.telegram_id is not None and target_user.telegram_id != tg_id:
            await message.answer(
                "⚠️ Этот аккаунт уже привязан к другому Telegram-профилю."
            )
            return

        # Если этот Telegram-аккаунт был привязан к другой записи — отвязываем
        prev_user = db.query(User).filter(User.telegram_id == tg_id).first()
        if prev_user is not None and prev_user.id != target_user.id:
            prev_user.telegram_id = None
            db.flush()

        target_user.telegram_id = tg_id
        db.commit()

        await message.answer(
            f"✅ Аккаунт успешно привязан!\n"
            f"Профиль: <b>{target_user.name}</b> ({target_user.email}).\n"
            "Теперь вы можете спрашивать о статусах своих заявок и готовности протоколов.",
            parse_mode="HTML",
        )
    except Exception:
        db.rollback()
        logger.exception("Ошибка привязки telegram_id=%s", tg_id)
        await message.answer("❌ Произошла ошибка при привязке аккаунта. Попробуйте позже.")
    finally:
        db.close()


@router.message(F.text)
async def handle_text(message: Message) -> None:
    tg_id = message.from_user.id
    text = (message.text or "").strip()
    if not text:
        return

    await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    history = _user_histories.setdefault(tg_id, [])
    try:
        assistant = _get_assistant()
        reply = await asyncio.to_thread(
            assistant.chat,
            text,
            tg_id,
            history,
        )
        # Ограничиваем длину истории в памяти
        if len(history) > MAX_HISTORY_ITEMS:
            _user_histories[tg_id] = history[-MAX_HISTORY_ITEMS:]
    except Exception:
        logger.exception("Ошибка при обращении к LabAssistant (tg_id=%s)", tg_id)
        reply = (
            "😔 Извините, сейчас возникла техническая ошибка при обработке запроса. "
            "Попробуйте ещё раз чуть позже."
        )

    await message.answer(reply)


# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

async def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN не задан. Укажите токен в Concrete_strength/.env"
        )

    # Прогреваем ассистента при запуске
    _get_assistant()

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Telegram-бот лаборатории запущен...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
