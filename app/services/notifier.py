from __future__ import annotations

import json
import urllib.error
import urllib.request

from app.config import Settings
from app.formatting import format_money


class TelegramNotifier:
    def __init__(self, settings: Settings):
        self.settings = settings

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.enable_telegram and self.settings.bot_token and self.settings.admin_chat_id)

    def build_message(self, lead: dict) -> str:
        contact = lead.get("normalized_phone") or lead.get("phone") or lead.get("email") or "контакт не указан"
        return "\n".join(
            [
                "Новая заявка",
                f"Клиент: {lead['name']}",
                f"Контакт: {contact}",
                f"Услуга: {lead.get('service_type') or 'не указана'}",
                f"Источник: {lead.get('source')}",
                f"Город: {lead.get('city') or 'не указан'}",
                f"Бюджет: {format_money(lead.get('budget'))}",
                f"Сообщение: {lead.get('message') or 'без сообщения'}",
                "Откройте LeadSync Dashboard для обработки.",
            ]
        )

    def notify_new_lead(self, lead: dict) -> dict:
        if not self.settings.enable_telegram:
            return {
                "status": "skipped",
                "event_type": "notification_disabled",
                "message": "Telegram выключен через ENABLE_TELEGRAM=false.",
            }
        if not self.settings.bot_token or not self.settings.admin_chat_id:
            return {
                "status": "skipped",
                "event_type": "telegram_skipped",
                "message": "Telegram не настроен: нужны BOT_TOKEN и ADMIN_CHAT_ID.",
            }

        url = f"https://api.telegram.org/bot{self.settings.bot_token}/sendMessage"
        body = json.dumps(
            {"chat_id": self.settings.admin_chat_id, "text": self.build_message(lead)},
            ensure_ascii=False,
        ).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                if response.status >= 400:
                    return {
                        "status": "failed",
                        "event_type": "telegram_failed",
                        "message": f"Telegram вернул HTTP {response.status}.",
                    }
        except urllib.error.URLError as exc:
            return {
                "status": "failed",
                "event_type": "telegram_failed",
                "message": f"Telegram недоступен: {exc.reason}.",
            }

        return {"status": "sent", "event_type": "telegram_sent", "message": "Telegram-уведомление отправлено менеджеру."}
