from __future__ import annotations

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import CASE_ROOT, get_settings
from app.db import get_connection
from app.formatting import format_compact_money, format_money
from app.repository import get_lead, list_delivery_logs, list_events, list_lead_events, list_leads, update_lead_status
from app.schemas import SOURCE_LABELS, SOURCES, STATUS_LABELS, STATUSES
from app.services.lead_processor import process_lead
from app.services.notifier import TelegramNotifier


router = APIRouter()
templates = Jinja2Templates(directory=CASE_ROOT / "app" / "templates")
templates.env.filters["money"] = format_money
templates.env.filters["compact_money"] = format_compact_money


def wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    requested_with = request.headers.get("x-requested-with", "")
    return "application/json" in accept or requested_with == "fetch"


@router.get("/leads")
def leads_page(request: Request, q: str = "", status_filter: str = "", source_filter: str = ""):
    if status_filter and status_filter not in STATUSES:
        raise HTTPException(status_code=400, detail="Некорректный фильтр статуса.")
    if source_filter and source_filter not in SOURCES:
        raise HTTPException(status_code=400, detail="Некорректный фильтр источника.")

    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        leads = list_leads(connection, q=q, status=status_filter, source=source_filter)

    return templates.TemplateResponse(
        request,
        "leads.html",
        {
            "request": request,
            "active_page": "leads",
            "leads": leads,
            "q": q,
            "selected_status": status_filter,
            "selected_source": source_filter,
            "statuses": STATUSES,
            "status_labels": STATUS_LABELS,
            "sources": SOURCES,
            "source_labels": SOURCE_LABELS,
        },
    )


@router.get("/leads/{lead_id}")
def lead_detail(request: Request, lead_id: int):
    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        lead = get_lead(connection, lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Заявка не найдена.")
        events = list_lead_events(connection, lead_id)
        deliveries = list_delivery_logs(connection, lead_id)

    return templates.TemplateResponse(
        request,
        "lead_detail.html",
        {
            "request": request,
            "active_page": "leads",
            "lead": lead,
            "events": events,
            "deliveries": deliveries,
            "statuses": STATUSES,
            "status_labels": STATUS_LABELS,
            "source_labels": SOURCE_LABELS,
        },
    )


@router.post("/intake")
def submit_intake(
    request: Request,
    name: str = Form(""),
    phone: str = Form(""),
    email: str = Form(""),
    source: str = Form("website"),
    service_type: str = Form(""),
    city: str = Form(""),
    budget: str = Form(""),
    message: str = Form(""),
):
    payload = {
        "name": name,
        "phone": phone,
        "email": email,
        "source": source,
        "service_type": service_type,
        "city": city,
        "budget": budget,
        "message": message,
    }
    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        result = process_lead(connection, payload, TelegramNotifier(settings), default_source="website")

    if result["errors"]:
        return templates.TemplateResponse(
            request,
            "intake.html",
            {
                "request": request,
                "active_page": "intake",
                "form_values": payload,
                "form_errors": result["errors"],
                "success": "",
                "lead_id": result["lead"]["id"],
                "statuses": STATUSES,
                "status_labels": STATUS_LABELS,
                "sources": SOURCES,
                "source_labels": SOURCE_LABELS,
            },
            status_code=400,
        )

    return RedirectResponse(f"/intake?success=1&lead_id={result['lead']['id']}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/leads/{lead_id}/status")
def update_status(request: Request, lead_id: int, status_value: str = Form("", alias="status")):
    if status_value not in STATUSES:
        return JSONResponse({"ok": False, "errors": {"status": "Выберите корректный статус."}}, status_code=400)

    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        if get_lead(connection, lead_id) is None:
            raise HTTPException(status_code=404, detail="Заявка не найдена.")
        lead = update_lead_status(connection, lead_id, status_value)

    if wants_json(request):
        return JSONResponse({"ok": True, "lead": lead})
    return RedirectResponse(f"/leads/{lead_id}", status_code=status.HTTP_303_SEE_OTHER)
