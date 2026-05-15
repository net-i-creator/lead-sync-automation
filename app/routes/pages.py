from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.config import CASE_ROOT, get_settings
from app.db import get_connection
from app.formatting import format_compact_money, format_money
from app.repository import (
    dashboard_metrics,
    latest_leads,
    list_delivery_logs,
    list_events,
    list_leads,
    source_segments,
    status_segments,
)
from app.schemas import SOURCE_LABELS, SOURCES, STATUS_LABELS, STATUSES
from app.services.notifier import TelegramNotifier


router = APIRouter()
templates = Jinja2Templates(directory=CASE_ROOT / "app" / "templates")
templates.env.filters["money"] = format_money
templates.env.filters["compact_money"] = format_compact_money


def base_context(request: Request, active_page: str) -> dict:
    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        leads = list_leads(connection)
        events = list_events(connection, limit=12)
        deliveries = list_delivery_logs(connection)

    notifier = TelegramNotifier(settings)
    return {
        "request": request,
        "active_page": active_page,
        "settings": settings,
        "telegram_configured": notifier.is_configured,
        "telegram_enabled": settings.enable_telegram,
        "leads": leads,
        "latest_leads": latest_leads(leads),
        "events": events,
        "deliveries": deliveries,
        "metrics": dashboard_metrics(leads, deliveries),
        "source_chart": source_segments(leads),
        "status_chart": status_segments(leads),
        "statuses": STATUSES,
        "status_labels": STATUS_LABELS,
        "sources": SOURCES,
        "source_labels": SOURCE_LABELS,
    }


@router.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html", base_context(request, "dashboard"))


@router.get("/intake")
def intake_page(request: Request, success: str = "", lead_id: int | None = None):
    context = base_context(request, "intake")
    context.update({"success": success, "lead_id": lead_id, "form_values": {}, "form_errors": {}})
    return templates.TemplateResponse(request, "intake.html", context)


@router.get("/events")
def events_page(request: Request):
    return templates.TemplateResponse(request, "events.html", base_context(request, "events"))


@router.get("/integrations")
def integrations_page(request: Request):
    return templates.TemplateResponse(request, "integrations.html", base_context(request, "integrations"))
