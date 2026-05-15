from __future__ import annotations

import json
import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL,
    service_type TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    budget INTEGER,
    message TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    quality_score INTEGER NOT NULL,
    normalized_phone TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lead_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    event_type TEXT NOT NULL,
    status TEXT NOT NULL,
    message TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS delivery_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    channel TEXT NOT NULL,
    status TEXT NOT NULL,
    response_text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(lead_id) REFERENCES leads(id) ON DELETE CASCADE
);
"""


SEED_LEADS = [
    {
        "name": "Анна Смирнова",
        "phone": "+7 999 123-45-67",
        "email": "anna.smirnova@example.ru",
        "source": "website",
        "service_type": "Ремонт кухни под ключ",
        "city": "Москва",
        "budget": 350000,
        "message": "Нужен ремонт кухни под ключ, желательно начать в июне. Есть дизайн-проект.",
        "status": "sent",
        "quality_score": 100,
        "normalized_phone": "+7 999 123-45-67",
    },
    {
        "name": "Илья Ковалев",
        "phone": "89165550124",
        "email": "",
        "source": "ads",
        "service_type": "Ремонт ванной",
        "city": "Химки",
        "budget": 220000,
        "message": "Заявка из рекламы. Нужно заменить плитку и сантехнику в ванной.",
        "status": "validated",
        "quality_score": 90,
        "normalized_phone": "+7 916 555-01-24",
    },
    {
        "name": "Мария Орлова",
        "phone": "+7 903 211-77-80",
        "email": "m.orlova@example.ru",
        "source": "avito",
        "service_type": "Косметический ремонт",
        "city": "Красногорск",
        "budget": 180000,
        "message": "Квартира под сдачу, нужен быстрый косметический ремонт до конца месяца.",
        "status": "contacted",
        "quality_score": 100,
        "normalized_phone": "+7 903 211-77-80",
    },
    {
        "name": "Павел Антонов",
        "phone": "",
        "email": "pavel.antonov@example.com",
        "source": "telegram",
        "service_type": "Черновой ремонт",
        "city": "Москва",
        "budget": None,
        "message": "Написал в мессенджере, просит оценить черновой ремонт новостройки.",
        "status": "new",
        "quality_score": 80,
        "normalized_phone": "",
    },
    {
        "name": "Без контакта",
        "phone": "",
        "email": "",
        "source": "webhook",
        "service_type": "Ремонт комнаты",
        "city": "",
        "budget": None,
        "message": "Короткая заявка без контактов из тестового вебхука.",
        "status": "invalid",
        "quality_score": 25,
        "normalized_phone": "",
    },
    {
        "name": "Сергей Данилов",
        "phone": "+7 925 800-43-19",
        "email": "",
        "source": "manual",
        "service_type": "Сервисный выезд мастера",
        "city": "Балашиха",
        "budget": 45000,
        "message": "Нужно устранить протечку после ремонта, срочный сервисный выезд.",
        "status": "failed",
        "quality_score": 90,
        "normalized_phone": "+7 925 800-43-19",
    },
]


def get_connection(database_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(database_path: Path) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with get_connection(database_path) as connection:
        connection.executescript(SCHEMA)
        lead_count = connection.execute("SELECT COUNT(*) AS count FROM leads").fetchone()["count"]
        if lead_count == 0:
            for lead in SEED_LEADS:
                cursor = connection.execute(
                    """
                    INSERT INTO leads (
                        name, phone, email, source, service_type, city, budget, message,
                        status, quality_score, normalized_phone
                    )
                    VALUES (
                        :name, :phone, :email, :source, :service_type, :city, :budget, :message,
                        :status, :quality_score, :normalized_phone
                    )
                    """,
                    lead,
                )
                lead_id = cursor.lastrowid
                connection.execute(
                    """
                    INSERT INTO lead_events (lead_id, event_type, status, message, payload_json)
                    VALUES (?, 'seed_created', ?, 'Демо-заявка добавлена в локальную базу.', ?)
                    """,
                    (lead_id, lead["status"], json.dumps({"source": lead["source"]}, ensure_ascii=False)),
                )
                delivery_status = "sent" if lead["status"] == "sent" else "skipped"
                delivery_text = "Демо-уведомление отмечено как отправленное." if delivery_status == "sent" else "Уведомление не отправлялось для демо-записи."
                connection.execute(
                    """
                    INSERT INTO delivery_logs (lead_id, channel, status, response_text)
                    VALUES (?, 'telegram', ?, ?)
                    """,
                    (lead_id, delivery_status, delivery_text),
                )
