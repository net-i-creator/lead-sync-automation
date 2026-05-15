# LeadSync Automation screenshots

Final portfolio screenshot set:

1. `01-dashboard-overview.png` — automation flow, metrics, source routing, recent events.
2. `02-lead-inbox.png` — filtered lead inbox with status and quality score.
3. `03-lead-detail.png` — normalized lead data, event timeline, delivery logs.
4. `04-intake-form.png` — public/demo intake form.
5. `05-events-log.png` — chronological processing log.
6. `06-integrations.png` — Telegram, SQLite, CSV, webhook controls.
7. `07-mobile-overview.png` — responsive dashboard on a narrow viewport.

## Regeneration

Run the local app:

```bash
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8002
```

Capture the listed pages from local demo data only. Do not show real `.env` values, Telegram tokens, webhook secrets, or private lead data in screenshots.
