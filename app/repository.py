from __future__ import annotations

import json
from datetime import date
from sqlite3 import Connection

from app.schemas import SOURCES, STATUSES


def row_to_dict(row) -> dict:
    return dict(row) if row is not None else {}


def list_leads(
    connection: Connection,
    q: str = "",
    status: str = "",
    source: str = "",
) -> list[dict]:
    query = "SELECT * FROM leads"
    clauses = []
    params: dict[str, str] = {}

    if q:
        clauses.append(
            """
            (
                name LIKE :q OR phone LIKE :q OR normalized_phone LIKE :q OR email LIKE :q
                OR service_type LIKE :q OR city LIKE :q OR message LIKE :q
            )
            """
        )
        params["q"] = f"%{q}%"
    if status:
        clauses.append("status = :status")
        params["status"] = status
    if source:
        clauses.append("source = :source")
        params["source"] = source

    if clauses:
        query += " WHERE " + " AND ".join(clauses)

    query += """
        ORDER BY
            CASE status
                WHEN 'failed' THEN 0
                WHEN 'invalid' THEN 1
                WHEN 'new' THEN 2
                WHEN 'validated' THEN 3
                ELSE 4
            END,
            created_at DESC,
            id DESC
    """
    return [row_to_dict(row) for row in connection.execute(query, params).fetchall()]


def get_lead(connection: Connection, lead_id: int) -> dict | None:
    row = connection.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    return row_to_dict(row) if row else None


def create_lead(connection: Connection, data: dict) -> dict:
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
        data,
    )
    return get_lead(connection, cursor.lastrowid)


def update_lead_status(connection: Connection, lead_id: int, status: str) -> dict | None:
    connection.execute(
        "UPDATE leads SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (status, lead_id),
    )
    lead = get_lead(connection, lead_id)
    if lead:
        create_event(connection, lead_id, "status_updated", status, f"Статус изменен на {status}.", {"status": status})
    return lead


def create_event(
    connection: Connection,
    lead_id: int | None,
    event_type: str,
    status: str,
    message: str,
    payload: dict | None = None,
) -> dict:
    cursor = connection.execute(
        """
        INSERT INTO lead_events (lead_id, event_type, status, message, payload_json)
        VALUES (?, ?, ?, ?, ?)
        """,
        (lead_id, event_type, status, message, json.dumps(payload or {}, ensure_ascii=False, sort_keys=True)),
    )
    row = connection.execute("SELECT * FROM lead_events WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_dict(row)


def create_delivery_log(connection: Connection, lead_id: int | None, channel: str, status: str, response_text: str) -> dict:
    cursor = connection.execute(
        """
        INSERT INTO delivery_logs (lead_id, channel, status, response_text)
        VALUES (?, ?, ?, ?)
        """,
        (lead_id, channel, status, response_text),
    )
    row = connection.execute("SELECT * FROM delivery_logs WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_dict(row)


def list_events(connection: Connection, limit: int = 100) -> list[dict]:
    rows = connection.execute(
        """
        SELECT lead_events.*, leads.name AS lead_name, leads.source AS source, leads.service_type AS service_type
        FROM lead_events
        LEFT JOIN leads ON leads.id = lead_events.lead_id
        ORDER BY lead_events.created_at DESC, lead_events.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [row_to_dict(row) for row in rows]


def list_lead_events(connection: Connection, lead_id: int) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM lead_events WHERE lead_id = ? ORDER BY created_at DESC, id DESC",
        (lead_id,),
    ).fetchall()
    return [row_to_dict(row) for row in rows]


def list_delivery_logs(connection: Connection, lead_id: int | None = None) -> list[dict]:
    if lead_id is None:
        rows = connection.execute(
            """
            SELECT delivery_logs.*, leads.name AS lead_name
            FROM delivery_logs
            LEFT JOIN leads ON leads.id = delivery_logs.lead_id
            ORDER BY delivery_logs.created_at DESC, delivery_logs.id DESC
            """
        ).fetchall()
    else:
        rows = connection.execute(
            "SELECT * FROM delivery_logs WHERE lead_id = ? ORDER BY created_at DESC, id DESC",
            (lead_id,),
        ).fetchall()
    return [row_to_dict(row) for row in rows]


def dashboard_metrics(leads: list[dict], delivery_logs: list[dict]) -> dict:
    today = date.today().isoformat()
    today_leads = [lead for lead in leads if lead["created_at"].startswith(today)]
    valid_leads = [lead for lead in leads if lead["status"] in ("validated", "sent", "contacted", "won")]
    failed_leads = [lead for lead in leads if lead["status"] in ("invalid", "failed")]
    sent_logs = [log for log in delivery_logs if log["channel"] == "telegram" and log["status"] == "sent"]
    average_quality = round(sum(lead["quality_score"] for lead in leads) / max(len(leads), 1))
    return {
        "today": len(today_leads),
        "validated": len(valid_leads),
        "failed": len(failed_leads),
        "sent_notifications": len(sent_logs),
        "average_quality": average_quality,
        "total": len(leads),
    }


def source_segments(leads: list[dict]) -> list[dict]:
    total = max(len(leads), 1)
    return [
        {
            "key": source,
            "count": len([lead for lead in leads if lead["source"] == source]),
            "percent": round((len([lead for lead in leads if lead["source"] == source]) / total) * 100),
        }
        for source in SOURCES
    ]


def status_segments(leads: list[dict]) -> list[dict]:
    total = max(len(leads), 1)
    return [
        {
            "key": status,
            "count": len([lead for lead in leads if lead["status"] == status]),
            "percent": round((len([lead for lead in leads if lead["status"] == status]) / total) * 100),
        }
        for status in STATUSES
    ]


def latest_leads(leads: list[dict], limit: int = 5) -> list[dict]:
    return sorted(leads, key=lambda lead: (lead["created_at"], lead["id"]), reverse=True)[:limit]
