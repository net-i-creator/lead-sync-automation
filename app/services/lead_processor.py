from __future__ import annotations

import re
from sqlite3 import Connection

from app.repository import create_delivery_log, create_event, create_lead
from app.schemas import SOURCES, LeadValidationResult
from app.services.notifier import TelegramNotifier


MIN_MEANINGFUL_MESSAGE_LENGTH = 12


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    if len(digits) == 10:
        digits = "7" + digits
    if len(digits) == 11 and digits.startswith("7"):
        return f"+7 {digits[1:4]} {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"
    return value.strip()


def parse_budget(value: str | int | None) -> int | None:
    if value in ("", None):
        return None
    if isinstance(value, int):
        if value < 0:
            raise ValueError("Бюджет не может быть отрицательным.")
        return value
    digits = re.sub(r"[^\d]", "", str(value))
    if not digits:
        raise ValueError("Бюджет должен содержать число.")
    budget = int(digits)
    if budget < 0:
        raise ValueError("Бюджет не может быть отрицательным.")
    return budget


def calculate_quality_score(data: dict) -> int:
    score = 0
    if data.get("phone") or data.get("email"):
        score += 30
    if data.get("service_type"):
        score += 20
    if data.get("city"):
        score += 15
    if data.get("budget") is not None:
        score += 15
    if len(data.get("message", "").strip()) >= MIN_MEANINGFUL_MESSAGE_LENGTH:
        score += 20
    return score


def normalize_and_validate(payload: dict, default_source: str = "webhook") -> LeadValidationResult:
    errors: dict[str, str] = {}
    raw_source = str(payload.get("source") or default_source).strip().lower()
    source = raw_source if raw_source in SOURCES else default_source
    phone = str(payload.get("phone") or "").strip()
    email = str(payload.get("email") or "").strip().lower()

    normalized = {
        "name": str(payload.get("name") or "").strip(),
        "phone": phone,
        "email": email,
        "source": source,
        "service_type": str(payload.get("service_type") or payload.get("service") or "").strip(),
        "city": str(payload.get("city") or "").strip(),
        "budget": None,
        "message": str(payload.get("message") or "").strip(),
        "normalized_phone": normalize_phone(phone),
    }

    if not normalized["name"]:
        errors["name"] = "Укажите имя клиента."
    if not normalized["phone"] and not normalized["email"]:
        errors["contact"] = "Укажите телефон или email."
    if email and "@" not in email:
        errors["email"] = "Email должен содержать @."
    try:
        normalized["budget"] = parse_budget(payload.get("budget"))
    except ValueError as exc:
        errors["budget"] = str(exc)
    if normalized["message"] and len(normalized["message"]) < MIN_MEANINGFUL_MESSAGE_LENGTH:
        errors["message"] = "Сообщение слишком короткое для обработки."

    quality_score = calculate_quality_score(normalized)
    return LeadValidationResult(normalized=normalized, errors=errors, quality_score=quality_score)


def process_lead(connection: Connection, payload: dict, notifier: TelegramNotifier, default_source: str = "webhook") -> dict:
    create_event(connection, None, "intake_received", "new", "Входящая заявка получена.", {"source": payload.get("source")})
    result = normalize_and_validate(payload, default_source=default_source)
    status = "invalid" if result.errors else "validated"
    lead_data = {
        **result.normalized,
        "status": status,
        "quality_score": result.quality_score,
    }
    lead = create_lead(connection, lead_data)
    create_event(
        connection,
        lead["id"],
        "validation_completed",
        status,
        "Заявка проверена и нормализована." if not result.errors else "Заявка сохранена как некорректная.",
        {"errors": result.errors, "quality_score": result.quality_score},
    )

    if result.errors:
        create_delivery_log(connection, lead["id"], "telegram", "skipped", "Некорректная заявка не отправлена менеджеру.")
        create_event(connection, lead["id"], "telegram_skipped", "invalid", "Уведомление пропущено из-за ошибок валидации.", result.errors)
        return {"lead": lead, "errors": result.errors, "notification": "skipped"}

    notification = notifier.notify_new_lead(lead)
    create_delivery_log(connection, lead["id"], "telegram", notification["status"], notification["message"])
    create_event(
        connection,
        lead["id"],
        notification["event_type"],
        "sent" if notification["status"] == "sent" else "validated",
        notification["message"],
        {"channel": "telegram"},
    )
    if notification["status"] == "sent":
        from app.repository import update_lead_status

        lead = update_lead_status(connection, lead["id"], "sent")
    return {"lead": lead, "errors": {}, "notification": notification["status"]}
