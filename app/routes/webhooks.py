from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import get_connection
from app.services.lead_processor import process_lead
from app.services.notifier import TelegramNotifier


router = APIRouter(prefix="/api")


@router.post("/leads")
async def api_create_lead(request: Request):
    payload = await request.json()
    if not isinstance(payload, dict):
        return JSONResponse({"ok": False, "errors": {"payload": "JSON должен быть объектом."}}, status_code=400)

    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        result = process_lead(connection, payload, TelegramNotifier(settings), default_source="webhook")

    status_code = 400 if result["errors"] else 201
    return JSONResponse(
        {
            "ok": not bool(result["errors"]),
            "lead": result["lead"],
            "errors": result["errors"],
            "notification": result["notification"],
        },
        status_code=status_code,
    )
