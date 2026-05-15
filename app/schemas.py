from __future__ import annotations

from dataclasses import dataclass


STATUSES = ("new", "validated", "sent", "contacted", "won", "lost", "invalid", "failed")
SOURCES = ("website", "ads", "telegram", "avito", "manual", "webhook")

STATUS_LABELS = {
    "new": "Новая",
    "validated": "Проверена",
    "sent": "Отправлена",
    "contacted": "Связались",
    "won": "Сделка",
    "lost": "Потеряна",
    "invalid": "Некорректна",
    "failed": "Сбой",
}

SOURCE_LABELS = {
    "website": "Форма сайта",
    "ads": "Реклама",
    "telegram": "Telegram",
    "avito": "Авито",
    "manual": "Вручную",
    "webhook": "Webhook",
}


@dataclass(frozen=True)
class LeadValidationResult:
    normalized: dict
    errors: dict[str, str]
    quality_score: int
