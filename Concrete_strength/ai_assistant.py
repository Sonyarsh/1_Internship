"""
AI-ассистент лаборатории на базе Google Gemini (google-genai SDK).

Возможности:
- system_instruction загружается динамически: актуальный прайс из БД/каталога + правила lab_rules.md
- Автопереключение на GEMINI_FALLBACK_MODEL при ошибках 503 / 429 / 404
- Tool-функции для безопасной проверки заявок владельца в PostgreSQL по telegram_id
  (статусы, сроки испытаний и готовность протоколов)
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types
from sqlalchemy import func
from sqlalchemy.orm import Session

try:
    import httpx
except ImportError:  # в проекте установлен httpx2 (зависимость google-genai)
    import httpx2 as httpx

# ---------------------------------------------------------------------------
# Загрузка конфигурации
# ---------------------------------------------------------------------------
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(_ENV_PATH)

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash").strip()
GEMINI_FALLBACK_MODEL: str = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
GEMINI_REQUEST_TIMEOUT_MS: int = int(os.getenv("GEMINI_REQUEST_TIMEOUT_MS", "12000") or "12000")

AI_PROVIDER: str = os.getenv("AI_PROVIDER", "deepseek").strip().lower()
DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL: str = os.getenv(
    "DEEPSEEK_BASE_URL",
    "https://openrouter.ai/api/v1/chat/completions",
).strip()
DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "openrouter/free").strip()
DEEPSEEK_TIMEOUT_SECONDS: float = float(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "15") or "15")

LAB_RULES_PATH = Path(__file__).resolve().parent / "lab_rules.md"

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Локальные импорты проекта
# ---------------------------------------------------------------------------
from database import SessionLocal  # noqa: E402
from protocol_lifecycle import PROTOCOL_MODELS, can_send_results  # noqa: E402
import service_order_model  # noqa: E402
from service_order_schemas import SERVICE_CATALOG  # noqa: E402
from user_model import User  # noqa: E402


# ---------------------------------------------------------------------------
# Справочники статусов и сроков
# ---------------------------------------------------------------------------

_STATUS_LABELS: dict[str, str] = {
    "new": "🆕 Новая — ожидает подтверждения",
    "confirmed": "✅ Подтверждена — ожидайте образцы или доставку",
    "in_progress": "🔬 В работе — испытание проводится",
    "completed": "🎉 Завершена — испытание выполнено",
    "cancelled": "❌ Отменена",
}

_PAYMENT_LABELS: dict[str, str] = {
    "unpaid": "💳 Счёт не выставлен",
    "invoiced": "🧾 Счёт выставлен — ожидается оплата",
    "paid": "✅ Оплачено",
}

_TESTING_TERMS: dict[str, str] = {
    "compression": "Подтверждение: 1 раб. день; испытание: 1–3 раб. дня; выдача протокола: до 5 раб. дней.",
    "frost": "Подтверждение: 1–2 раб. дня; насыщение: 4–7 сут.; циклы: 2–8 недель (общий срок 1–3 мес.); протокол: до 5 раб. дней после циклов.",
    "waterproof": "Подтверждение: 1 раб. день; испытание: 3–10 раб. дней; выдача протокола: до 3 раб. дней.",
    "core": "Подтверждение: 1 раб. день; подготовка кернов: 1–2 раб. дня; испытание: 1–2 раб. дня; протокол: до 5 раб. дней.",
}


# ---------------------------------------------------------------------------
# Вспомогательные функции
# ---------------------------------------------------------------------------

def _load_lab_rules() -> str:
    """Читает файл правил лаборатории."""
    if LAB_RULES_PATH.exists():
        return LAB_RULES_PATH.read_text(encoding="utf-8")
    logger.warning("lab_rules.md не найден по пути %s", LAB_RULES_PATH)
    return ""


def _build_services_text() -> str:
    """Формирует текстовый список услуг и цен из каталога."""
    lines = ["## Актуальный прайс-лист услуг лаборатории\n"]
    for key, meta in SERVICE_CATALOG.items():
        lines.append(
            f"- **{meta['title']}** (код: `{key}`)\n"
            f"  Цена: {meta['price_label']} | Норматив: {meta['norm']}"
        )
    return "\n".join(lines)


def _build_system_instruction() -> str:
    """Собирает полный system_instruction: роль + прайс + правила."""
    services_text = _build_services_text()
    lab_rules = _load_lab_rules()

    return f"""Ты — вежливый и профессиональный AI-ассистент строительной лаборатории.
Твоя задача — консультировать клиентов по услугам испытания строительных материалов,
отвечать на вопросы о сроках, ценах, правилах отбора образцов и помогать проверить
статус заявки, сроки испытаний и готовность протоколов.

Отвечай только на русском языке. Будь точен, лаконичен и дружелюбен.
Если клиент спрашивает о своей заявке по номеру — используй `get_application_info`.
Если клиент спрашивает, какие у него есть заявки (без номера) — используй `list_my_applications`.
Если аккаунт пользователя в Telegram не привязан — вежливо предложи ему выполнить команду `/link <email или телефон>`.
Если вопрос выходит за рамки деятельности лаборатории — вежливо перенаправь
клиента к профильному специалисту.

---

{services_text}

---

{lab_rules}
"""


def _is_fallback_error(exc: Exception) -> bool:
    """Проверяет, является ли ошибка поводом для переключения на резервную модель (503/429/404)."""
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (404, 429, 503):
        return True
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("503", "429", "404", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "NOT_FOUND")
    )


def _list_available_flash_models(client: genai.Client) -> list[str]:
    """Возвращает список доступных Flash-моделей через API."""
    try:
        return [
            (m.name or "").removeprefix("models/")
            for m in client.models.list()
            if "flash" in (m.name or "").lower()
        ]
    except Exception as exc:
        logger.error("Не удалось получить список моделей: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Работа с заявками и протоколами в PostgreSQL
# ---------------------------------------------------------------------------

def _is_order_owner(order: service_order_model.ServiceOrder, user: User) -> bool:
    """Проверяет, принадлежит ли заявка пользователю."""
    if order.user_id is not None:
        return order.user_id == user.id
    if order.email and user.email:
        return order.email.strip().lower() == user.email.strip().lower()
    return False


def _collect_linked_protocols(db: Session, order: service_order_model.ServiceOrder) -> list[dict[str, Any]]:
    """Собирает протоколы, привязанные к заявке, из всех таблиц испытаний."""
    protocols: list[dict[str, Any]] = []
    can_issue = can_send_results(order)

    for kind, (model_cls, label) in PROTOCOL_MODELS.items():
        rows = (
            db.query(model_cls)
            .filter(model_cls.service_order_id == order.id)
            .all()
        )
        for p in rows:
            work_status = getattr(p, "work_status", "in_progress")
            protocols.append(
                {
                    "protocol_id": p.id,
                    "kind": kind,
                    "title": label,
                    "work_status": work_status,
                    "work_status_label": (
                        "Готов" if work_status == "completed" else "В работе"
                    ),
                    "ready_for_issue": (work_status == "completed" and can_issue),
                }
            )
    return protocols


def _build_order_payload(db: Session, order: service_order_model.ServiceOrder) -> dict[str, Any]:
    """Формирует безопасный словарь с данными заявки, сроками и готовностью протоколов."""
    protocols = _collect_linked_protocols(db, order)
    can_issue = can_send_results(order)

    if protocols:
        completed_count = sum(1 for p in protocols if p["work_status"] == "completed")
        if completed_count == len(protocols) and can_issue:
            protocol_summary = (
                f"Все протоколы ({completed_count}/{len(protocols)}) готовы и доступны к выдаче."
            )
        elif completed_count == len(protocols):
            protocol_summary = (
                f"Протоколы ({completed_count}/{len(protocols)}) оформлены, "
                "ожидается завершение/оплата заявки для выдачи."
            )
        else:
            protocol_summary = (
                f"Готово протоколов: {completed_count} из {len(protocols)}."
            )
    else:
        if order.status == "completed" and can_issue:
            protocol_summary = "Испытание завершено, заявка оплачена — протокол готов к выдаче."
        elif order.status == "completed":
            protocol_summary = "Испытание завершено; выдача протокола возможна после оплаты."
        else:
            protocol_summary = "Протокол ещё формируется (испытание не завершено)."

    return {
        "application_id": order.id,
        "service_key": order.service_key,
        "service_title": order.service_title,
        "quantity": order.quantity,
        "status": order.status,
        "status_label": _STATUS_LABELS.get(order.status, order.status),
        "payment_status": order.payment_status,
        "payment_label": _PAYMENT_LABELS.get(order.payment_status, order.payment_status),
        "testing_terms": _TESTING_TERMS.get(
            order.service_key,
            "Срок уточняется индивидуально у специалиста лаборатории.",
        ),
        "protocol_ready": bool(
            order.status == "completed"
            and can_issue
            and (not protocols or all(p["work_status"] == "completed" for p in protocols))
        ),
        "protocol_summary": protocol_summary,
        "protocols": protocols,
        "created_at": order.created_at.strftime("%d.%m.%Y %H:%M") if order.created_at else None,
        "updated_at": order.updated_at.strftime("%d.%m.%Y %H:%M") if order.updated_at else None,
    }


def _resolve_user(
    db: Session,
    telegram_user_id: int | None = None,
    user_id: int | None = None,
) -> User | None:
    """Находит пользователя в PostgreSQL по user_id (JWT) или telegram_id."""
    if user_id is not None:
        return db.query(User).filter(User.id == user_id).first()
    if telegram_user_id:
        return db.query(User).filter(User.telegram_id == telegram_user_id).first()
    return None


def get_application_info(
    application_id: int,
    telegram_user_id: int,
    *,
    user_id: int | None = None,
) -> dict[str, Any]:
    """
    Безопасно возвращает информацию о заявке для её владельца из PostgreSQL.

    Проверяет привязку telegram_id (или user_id при вызове из FastAPI)
    и принадлежность заявки пользователю.
    """
    db: Session = SessionLocal()
    try:
        user = _resolve_user(db, telegram_user_id=telegram_user_id, user_id=user_id)
        if user is None:
            return {
                "error": (
                    "Ваш Telegram-аккаунт не привязан к учётной записи на сайте. "
                    "Выполните команду /link <email или телефон> для привязки."
                )
            }

        order = (
            db.query(service_order_model.ServiceOrder)
            .filter(service_order_model.ServiceOrder.id == application_id)
            .first()
        )
        if order is None:
            return {"error": f"Заявка #{application_id} не найдена."}

        if not _is_order_owner(order, user):
            return {
                "error": "Доступ запрещён: заявка принадлежит другому пользователю."
            }

        return _build_order_payload(db, order)
    except Exception as exc:
        logger.exception("Ошибка при получении информации о заявке %s", application_id)
        return {"error": f"Внутренняя ошибка: {exc}"}
    finally:
        db.close()


def list_my_applications(
    telegram_user_id: int,
    *,
    user_id: int | None = None,
) -> dict[str, Any]:
    """
    Возвращает список заявок текущего пользователя (по telegram_id или user_id).
    """
    db: Session = SessionLocal()
    try:
        user = _resolve_user(db, telegram_user_id=telegram_user_id, user_id=user_id)
        if user is None:
            return {
                "error": (
                    "Ваш Telegram-аккаунт не привязан к учётной записи на сайте. "
                    "Выполните команду /link <email или телефон> для привязки."
                )
            }

        orders = (
            db.query(service_order_model.ServiceOrder)
            .filter(
                (service_order_model.ServiceOrder.user_id == user.id)
                | (
                    (service_order_model.ServiceOrder.user_id.is_(None))
                    & (service_order_model.ServiceOrder.email == user.email.lower())
                )
            )
            .order_by(service_order_model.ServiceOrder.id.desc())
            .limit(10)
            .all()
        )

        if not orders:
            return {"applications": [], "message": "У вас пока нет оформленных заявок."}

        return {
            "applications": [_build_order_payload(db, o) for o in orders],
        }
    except Exception as exc:
        logger.exception("Ошибка при получении списка заявок пользователя")
        return {"error": f"Внутренняя ошибка: {exc}"}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Описание инструментов для Gemini Function Calling
# ---------------------------------------------------------------------------

_LAB_TOOLS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="get_application_info",
            description=(
                "Возвращает статус заявки на испытание по её номеру, сроки испытаний "
                "и готовность протоколов. Проверяет, что заявка принадлежит пользователю."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "application_id": types.Schema(
                        type=types.Type.INTEGER,
                        description="Числовой ID заявки (например, 42).",
                    ),
                    "telegram_user_id": types.Schema(
                        type=types.Type.INTEGER,
                        description="Telegram user_id отправителя запроса.",
                    ),
                },
                required=["application_id", "telegram_user_id"],
            ),
        ),
        types.FunctionDeclaration(
            name="list_my_applications",
            description=(
                "Возвращает список последних заявок текущего пользователя, "
                "их статусы, сроки и готовность протоколов."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "telegram_user_id": types.Schema(
                        type=types.Type.INTEGER,
                        description="Telegram user_id отправителя запроса.",
                    ),
                },
                required=["telegram_user_id"],
            ),
        ),
    ]
)


# ---------------------------------------------------------------------------
# Основной класс ассистента
# ---------------------------------------------------------------------------

_OPENAI_LAB_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_application_info",
            "description": (
                "Возвращает статус заявки на испытание по её номеру, сроки испытаний "
                "и готовность протоколов. Проверяет, что заявка принадлежит пользователю."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "application_id": {
                        "type": "integer",
                        "description": "Числовой ID заявки (например, 42).",
                    },
                    "telegram_user_id": {
                        "type": "integer",
                        "description": "Telegram user_id отправителя запроса.",
                    },
                },
                "required": ["application_id", "telegram_user_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_my_applications",
            "description": (
                "Возвращает список последних заявок текущего пользователя, "
                "их статусы, сроки и готовность протоколов."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "telegram_user_id": {
                        "type": "integer",
                        "description": "Telegram user_id отправителя запроса.",
                    },
                },
                "required": ["telegram_user_id"],
            },
        },
    },
]


_WEB_CHAT_FORMAT_RULE = """
## Правила формата ответа для веб-чата (ОБЯЗАТЕЛЬНО)
- Отвечай ТОЛЬКО естественным человеческим текстом на русском языке.
- НИКОГДА не выводи JSON-блоки (`{...}`, ```json ... ```), вызовы функций или инструментов (`{"tool": ...}`, `get_application_info`, `list_my_applications`), служебные объекты или технические названия полей БД (`service_code`, `protocol_status`, `payment_status`, `user_id` и т.п.).
- Вся актуальная информация по заявкам пользователя уже передана тебе в контексте ниже — используй её напрямую, без вызова каких-либо функций.
""".strip()


def _sanitize_web_reply(text: str) -> str:
    """
    Удаляет случайные начальные JSON-блоки / воображаемые вызовы инструментов
    вида `{"tool": ...}` или `{"application": ...}` из ответа модели.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return "Извините, не удалось сформировать ответ."

    # 1. Убираем начальные ```json ... ``` или ``` ... ``` блоки, содержащие JSON/tool
    while True:
        fence_match = re.match(
            r"^\s*```(?:json)?\s*\n?(\{[\s\S]*?\})\s*\n?```\s*",
            cleaned,
            flags=re.IGNORECASE,
        )
        if not fence_match:
            break
        cleaned = cleaned[fence_match.end():].lstrip()

    # 2. Убираем начальные сырые JSON-объекты (однострочные и многострочные),
    # если внутри есть служебные ключи вроде tool / application / function / arguments
    decoder = json.JSONDecoder()
    while cleaned.startswith("{"):
        try:
            obj, end_idx = decoder.raw_decode(cleaned)
        except json.JSONDecodeError:
            break
        if isinstance(obj, dict) and any(
            k in obj for k in ("tool", "application", "application_id", "function", "name", "arguments")
        ):
            remainder = cleaned[end_idx:].lstrip(" \t\r\n,;")
            if remainder:
                cleaned = remainder
                continue
        break

    return cleaned or "Извините, не удалось сформировать ответ."


class LabAssistant:
    """AI-ассистент лаборатории (OpenAI-совместимый провайдер + фолбэк на Gemini)."""

    def __init__(self) -> None:
        if not DEEPSEEK_API_KEY and not GEMINI_API_KEY:
            raise ValueError(
                "Не задан ни DEEPSEEK_API_KEY, ни GEMINI_API_KEY в Concrete_strength/.env"
            )

        self.provider = AI_PROVIDER
        self.deepseek_api_key = DEEPSEEK_API_KEY
        self.deepseek_base_url = DEEPSEEK_BASE_URL
        self.deepseek_model = DEEPSEEK_MODEL

        self.client: genai.Client | None = None
        if GEMINI_API_KEY:
            self.client = genai.Client(
                api_key=GEMINI_API_KEY,
                http_options=types.HttpOptions(
                    timeout=GEMINI_REQUEST_TIMEOUT_MS,
                    # Отключаем встроенные ретраи SDK (по умолчанию 5 попыток до 60с),
                    # чтобы каскад сразу переключался на следующую быструю модель.
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        self.model = GEMINI_MODEL
        self.fallback_model = GEMINI_FALLBACK_MODEL
        self._system_instruction: str | None = None

    @property
    def system_instruction(self) -> str:
        """Ленивая загрузка system_instruction с актуальным прайсом и правилами."""
        if self._system_instruction is None:
            self._system_instruction = _build_system_instruction()
        return self._system_instruction

    def refresh_system_instruction(self) -> None:
        """Принудительно обновить system_instruction."""
        self._system_instruction = _build_system_instruction()

    _CASCADE_FALLBACK_MODELS: tuple[str, ...] = (
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.6-flash",
        "gemini-3.7-flash",
        "gemini-2.5-flash",
    )

    def _generate_with_fallback(
        self,
        contents: list[types.Content],
        config: types.GenerateContentConfig,
    ):
        """
        Вызывает generate_content с каскадным перебором моделей при ошибках 503/429/404:
        GEMINI_MODEL -> GEMINI_FALLBACK_MODEL -> gemini-3.5-flash-lite -> gemini-3.5-flash ->
        gemini-3.6-flash -> gemini-3.7-flash -> gemini-2.5-flash.
        """
        candidates = list(
            dict.fromkeys(
                m
                for m in (self.model, self.fallback_model, *self._CASCADE_FALLBACK_MODELS)
                if m
            )
        )

        last_exc: Exception | None = None
        for idx, model_name in enumerate(candidates):
            t0 = time.perf_counter()
            try:
                resp = self.client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                logger.info(
                    "Gemini ответил моделью '%s' за %.2f с",
                    model_name,
                    time.perf_counter() - t0,
                )
                return resp
            except Exception as exc:
                # Если конкретная модель не поддерживает thinking_budget=0 — повторяем без него
                if (
                    getattr(config, "thinking_config", None) is not None
                    and "thinking" in str(exc).lower()
                ):
                    try:
                        no_think_cfg = config.model_copy(update={"thinking_config": None})
                        resp = self.client.models.generate_content(
                            model=model_name,
                            contents=contents,
                            config=no_think_cfg,
                        )
                        logger.info(
                            "Gemini ответил моделью '%s' (без thinking_config) за %.2f с",
                            model_name,
                            time.perf_counter() - t0,
                        )
                        return resp
                    except Exception as inner_exc:
                        exc = inner_exc

                last_exc = exc
                if not _is_fallback_error(exc):
                    raise

                has_next = idx + 1 < len(candidates)
                if has_next:
                    logger.warning(
                        "Модель '%s' вернула ошибку за %.2f с (%s). Переключаюсь на '%s'.",
                        model_name,
                        time.perf_counter() - t0,
                        exc,
                        candidates[idx + 1],
                    )
                else:
                    flash = _list_available_flash_models(self.client)
                    logger.error(
                        "Все модели каскада %s недоступны (%s). Доступные Flash-модели: %s",
                        candidates,
                        exc,
                        flash,
                    )

        assert last_exc is not None
        raise last_exc

    def _handle_tool_call(
        self,
        func_name: str,
        func_args: dict[str, Any],
        telegram_user_id: int,
        user_id: int | None = None,
    ) -> Any:
        """Диспетчер вызовов tool-функций."""
        if func_name == "get_application_info":
            app_id = int(func_args.get("application_id", 0))
            return get_application_info(
                application_id=app_id,
                telegram_user_id=telegram_user_id,
                user_id=user_id,
            )
        if func_name == "list_my_applications":
            return list_my_applications(
                telegram_user_id=telegram_user_id,
                user_id=user_id,
            )
        return {"error": f"Неизвестная функция: {func_name}"}

    def _use_openai_compatible(self) -> bool:
        return self.provider == "deepseek" and bool(self.deepseek_api_key)

    def _call_openai_compatible(
        self,
        openai_messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Выполняет POST-запрос к OpenAI-совместимому API (OpenRouter / DeepSeek)."""
        payload: dict[str, Any] = {
            "model": self.deepseek_model,
            "messages": openai_messages,
        }
        if tools:
            payload["tools"] = tools

        headers = {
            "Authorization": f"Bearer {self.deepseek_api_key}",
            "Content-Type": "application/json",
        }
        t0 = time.perf_counter()
        resp = httpx.post(
            self.deepseek_base_url,
            json=payload,
            headers=headers,
            timeout=DEEPSEEK_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        if not choices or not isinstance(choices[0], dict) or "message" not in choices[0]:
            raise RuntimeError(f"Некорректный ответ OpenAI-совместимого API: {data}")
        logger.info(
            "OpenAI-совместимый API (%s) ответил за %.2f с",
            self.deepseek_model,
            time.perf_counter() - t0,
        )
        return choices[0]["message"]

    def _chat_via_openai_compatible(
        self,
        user_message: str,
        telegram_user_id: int,
        history: list[types.Content] | None,
        user_id: int | None,
    ) -> str:
        """Диалог для Telegram-бота через OpenAI-совместимый API (с поддержкой tool calls)."""
        openai_messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_instruction}
        ]
        for item in (history or []):
            role = "assistant" if item.role == "model" else "user"
            text_parts = [p.text for p in (item.parts or []) if getattr(p, "text", None)]
            if text_parts:
                openai_messages.append({"role": role, "content": "\n".join(text_parts)})
        openai_messages.append({"role": "user", "content": user_message})

        use_tools = True
        while True:
            try:
                msg = self._call_openai_compatible(
                    openai_messages,
                    tools=_OPENAI_LAB_TOOLS if use_tools else None,
                )
            except Exception as exc:
                # Некоторые бесплатные модели на OpenRouter не поддерживают tools — повторяем без tools
                if use_tools and ("400" in str(exc) or "tool" in str(exc).lower()):
                    use_tools = False
                    msg = self._call_openai_compatible(openai_messages, tools=None)
                else:
                    raise

            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                reply_text = (msg.get("content") or "").strip()
                if not reply_text:
                    raise RuntimeError("Пустой ответ от OpenAI-совместимого API")
                if history is not None:
                    history.append(
                        types.Content(
                            role="user",
                            parts=[types.Part.from_text(text=user_message)],
                        )
                    )
                    history.append(
                        types.Content(
                            role="model",
                            parts=[types.Part.from_text(text=reply_text)],
                        )
                    )
                return reply_text

            openai_messages.append(msg)
            for tc in tool_calls:
                fn = tc.get("function") or {}
                fn_name = fn.get("name", "")
                raw_args = fn.get("arguments") or "{}"
                args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                result = self._handle_tool_call(
                    func_name=fn_name,
                    func_args=args,
                    telegram_user_id=telegram_user_id,
                    user_id=user_id,
                )
                openai_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", fn_name),
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

    def chat(
        self,
        user_message: str,
        telegram_user_id: int = 0,
        history: list[types.Content] | None = None,
        *,
        user_id: int | None = None,
    ) -> str:
        """
        Отправляет сообщение модели, обрабатывает tool-вызовы и возвращает ответ.
        Если передан список `history`, он дополняется новыми сообщениями диалога.
        """
        if self._use_openai_compatible():
            try:
                return self._chat_via_openai_compatible(
                    user_message=user_message,
                    telegram_user_id=telegram_user_id,
                    history=history,
                    user_id=user_id,
                )
            except Exception as exc:
                if self.client is None:
                    raise
                logger.warning(
                    "OpenAI-совместимый API недоступен (%s). Переключаюсь на Gemini.",
                    exc,
                )

        if self.client is None:
            raise ValueError("GEMINI_API_KEY не задан для фолбэка на Gemini.")

        working_contents: list[types.Content] = list(history or [])
        user_content = types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)],
        )
        working_contents.append(user_content)

        config = types.GenerateContentConfig(
            system_instruction=self.system_instruction,
            tools=[_LAB_TOOLS],
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )

        while True:
            response = self._generate_with_fallback(
                contents=working_contents,
                config=config,
            )

            candidate = response.candidates[0] if response.candidates else None
            if candidate is None or candidate.content is None:
                return "Извините, не удалось получить ответ от модели."

            tool_calls = [
                part
                for part in (candidate.content.parts or [])
                if part.function_call is not None
            ]

            if not tool_calls:
                reply_text = response.text or "Извините, пустой ответ от модели."
                if history is not None:
                    history.append(user_content)
                    history.append(
                        types.Content(
                            role="model",
                            parts=[types.Part.from_text(text=reply_text)],
                        )
                    )
                return reply_text

            working_contents.append(candidate.content)

            tool_response_parts: list[types.Part] = []
            for part in tool_calls:
                fc = part.function_call
                result = self._handle_tool_call(
                    func_name=fc.name,
                    func_args=dict(fc.args or {}),
                    telegram_user_id=telegram_user_id,
                    user_id=user_id,
                )
                tool_response_parts.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response=result,
                    )
                )

            working_contents.append(
                types.Content(role="tool", parts=tool_response_parts)
            )

    def chat_messages(
        self,
        messages: list[dict[str, str]],
        extra_context: str = "",
        max_history: int = 12,
    ) -> str:
        """
        Генерирует ответ по массиву сообщений веб-чата [{role, content}].
        Обрезает историю до последних `max_history` сообщений для экономии токенов.
        """
        cleaned = [
            m
            for m in messages
            if (m.get("content") or "").strip()
        ][-max_history:]

        if not cleaned:
            return "Пожалуйста, введите вопрос."

        sys_instruction = f"{self.system_instruction}\n\n---\n{_WEB_CHAT_FORMAT_RULE}"
        if extra_context:
            sys_instruction = f"{sys_instruction}\n\n---\n{extra_context}"

        if self._use_openai_compatible():
            openai_messages: list[dict[str, Any]] = [
                {"role": "system", "content": sys_instruction}
            ]
            for item in cleaned:
                role = "assistant" if item.get("role") == "assistant" else "user"
                openai_messages.append({"role": role, "content": item["content"].strip()})
            try:
                msg = self._call_openai_compatible(openai_messages)
                reply_text = (msg.get("content") or "").strip()
                if reply_text:
                    return _sanitize_web_reply(reply_text)
                raise RuntimeError("Пустой ответ от OpenAI-совместимого API")
            except Exception as exc:
                if self.client is None:
                    raise
                logger.warning(
                    "OpenAI-совместимый API недоступен (%s). Переключаюсь на Gemini.",
                    exc,
                )

        if self.client is None:
            raise ValueError("GEMINI_API_KEY не задан для фолбэка на Gemini.")

        contents: list[types.Content] = []
        for item in cleaned:
            role = "model" if item.get("role") == "assistant" else "user"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=item["content"].strip())],
                )
            )

        config = types.GenerateContentConfig(
            system_instruction=sys_instruction,
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )

        response = self._generate_with_fallback(
            contents=contents,
            config=config,
        )
        return _sanitize_web_reply(response.text or "")


def _get_protocol_readiness_label(
    db: Session,
    order: service_order_model.ServiceOrder,
) -> str:
    """Короткая метка готовности протокола для компактного контекста."""
    has_any = False
    all_completed = True
    for _kind, (model_cls, _label) in PROTOCOL_MODELS.items():
        rows = (
            db.query(model_cls.work_status)
            .filter(model_cls.service_order_id == order.id)
            .all()
        )
        for (work_status,) in rows:
            has_any = True
            if work_status != "completed":
                all_completed = False

    if has_any:
        if all_completed and order.payment_status == "paid":
            return "готов к выдаче"
        if all_completed:
            return "оформлен (ожидает оплаты)"
        return "в работе"

    if order.status == "completed" and order.payment_status == "paid":
        return "готов"
    if order.status == "completed":
        return "испытание завершено (ожидает оплаты)"
    return "не готов"


def build_orders_context_for_user(
    user: User | None,
    *,
    user_limit: int = 10,
    admin_limit: int = 15,
) -> str:
    """
    Формирует сжатую сводку по заявкам из PostgreSQL для системного контекста Gemini
    без паролей и лишних технических полей.
    """
    if user is None:
        return (
            "## Контекст пользователя\n"
            "Пользователь НЕ авторизован на сайте. Отвечай только на общие вопросы "
            "об услугах, ценах и правилах отбора образцов. Если спрашивает про статус заявки — "
            "вежливо предложи войти в аккаунт на сайте."
        )

    db: Session = SessionLocal()
    try:
        if user.role == "admin":
            counts = (
                db.query(
                    service_order_model.ServiceOrder.status,
                    func.count(service_order_model.ServiceOrder.id),
                )
                .group_by(service_order_model.ServiceOrder.status)
                .all()
            )
            stats_str = ", ".join(f"{st}: {cnt}" for st, cnt in counts) or "нет заявок"
            orders = (
                db.query(service_order_model.ServiceOrder)
                .order_by(service_order_model.ServiceOrder.id.desc())
                .limit(admin_limit)
                .all()
            )
            lines = [
                f"## Контекст администратора ({user.name})",
                f"Статистика заявок по статусам: {stats_str}.",
                f"Последние заявки (до {admin_limit} шт.):",
            ]
            if not orders:
                lines.append("Заявок в системе пока нет.")
            for o in orders:
                dt = o.created_at.strftime("%d.%m.%Y") if o.created_at else "—"
                proto = _get_protocol_readiness_label(db, o)
                lines.append(
                    f"- #{o.id} | Клиент: {o.name} | {o.service_title} | "
                    f"{dt} | Статус: {o.status} | Оплата: {o.payment_status} | Протокол: {proto}"
                )
            return "\n".join(lines)

        orders = (
            db.query(service_order_model.ServiceOrder)
            .filter(
                (service_order_model.ServiceOrder.user_id == user.id)
                | (
                    (service_order_model.ServiceOrder.user_id.is_(None))
                    & (service_order_model.ServiceOrder.email == user.email.lower())
                )
            )
            .order_by(service_order_model.ServiceOrder.id.desc())
            .limit(user_limit)
            .all()
        )
        lines = [
            f"## Контекст авторизованного клиента ({user.name})",
            "Отвечай по заявкам ТОЛЬКО из списка ниже. Доступ к чужим заявкам строго запрещён.",
            f"Последние заявки пользователя (до {user_limit} шт.):",
        ]
        if not orders:
            lines.append("У пользователя пока нет оформленных заявок.")
        for o in orders:
            dt = o.created_at.strftime("%d.%m.%Y") if o.created_at else "—"
            proto = _get_protocol_readiness_label(db, o)
            lines.append(
                f"- #{o.id} | {o.service_title} | {dt} | "
                f"Статус: {o.status} | Оплата: {o.payment_status} | Протокол: {proto}"
            )
        return "\n".join(lines)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Быстрый тест / демо (python ai_assistant.py)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    print("=== Инициализация AI-ассистента лаборатории ===")
    try:
        assistant = LabAssistant()
    except ValueError as e:
        print(f"\n❌ {e}")
        sys.exit(1)

    print(f"✅ Основная модель: {assistant.model} | Резервная: {assistant.fallback_model}\n")

    questions = [
        "Привет! Какие услуги вы предоставляете?",
        "Сколько стоит испытание на морозостойкость и сколько образцов нужно?",
        "Какой статус моей заявки #1?",
    ]

    TG_USER_ID = 6628747558

    for q in questions:
        print(f"👤 Пользователь: {q}")
        answer = assistant.chat(user_message=q, telegram_user_id=TG_USER_ID)
        print(f"🤖 Ассистент: {answer}\n{'-' * 60}")
