from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import Response

from app.config import get_settings
from app.db import get_connection
from app.repository import list_leads
from app.services.exporter import leads_to_csv


router = APIRouter()


@router.get("/export/leads.csv")
def export_leads_csv():
    settings = get_settings()
    with get_connection(settings.database_path) as connection:
        leads = list_leads(connection)
    csv_text = leads_to_csv(leads)
    return Response(
        content="\ufeff" + csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="leadsync-leads.csv"'},
    )
