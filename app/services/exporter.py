from __future__ import annotations

import csv
import io


CSV_FIELDS = [
    "id",
    "name",
    "phone",
    "normalized_phone",
    "email",
    "source",
    "service_type",
    "city",
    "budget",
    "status",
    "quality_score",
    "message",
    "created_at",
    "updated_at",
]


def leads_to_csv(leads: list[dict]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for lead in leads:
        writer.writerow(lead)
    return output.getvalue()
