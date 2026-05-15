# LeadSync Automation

LeadSync Automation is a portfolio backend automation case for small service businesses that receive leads from forms, ads, messengers, Avito, and manual entries.

Default scenario: a renovation/service company where requests arrive from different channels, get lost in chats or spreadsheets, and managers need a reliable processing trail.

## What it does

- Accepts leads from a web form and a JSON webhook.
- Validates required fields and contact data.
- Normalizes Russian phone numbers.
- Parses budget values and calculates a lead quality score.
- Stores leads in SQLite.
- Writes every processing step to an event log.
- Logs Telegram delivery status without exposing secrets.
- Exports all leads to UTF-8 CSV.
- Shows a Russian automation control dashboard, not a generic CRM page.

## Stack

- Python
- FastAPI
- Jinja2
- SQLite
- Plain CSS
- Plain JavaScript
- pytest

No auth, no Docker, no frontend framework, no paid APIs, no LLM/AI integration.

## Local run

```bash
cd cases/lead-sync-automation
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload
```

Open:

- Dashboard: `http://127.0.0.1:8000/`
- Intake form: `http://127.0.0.1:8000/intake`
- Leads: `http://127.0.0.1:8000/leads`
- Events: `http://127.0.0.1:8000/events`
- Integrations: `http://127.0.0.1:8000/integrations`
- CSV export: `http://127.0.0.1:8000/export/leads.csv`

SQLite is created automatically at `data/leadsync.db`. If the database is empty, the app seeds realistic demo leads and events.

## Webhook example

```bash
curl -X POST http://127.0.0.1:8000/api/leads \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Анна Смирнова",
    "phone": "+7 999 123-45-67",
    "email": "anna@example.com",
    "source": "website",
    "service_type": "Ремонт кухни",
    "city": "Москва",
    "budget": "350000",
    "message": "Нужен ремонт кухни под ключ"
  }'
```

Invalid leads are stored with status `invalid` and visible errors in the API response. This keeps the audit trail intact.

## Telegram setup

Copy `.env.example` to `.env` and fill values only locally:

```env
BOT_TOKEN=
ADMIN_CHAT_ID=
DATABASE_URL=sqlite:///data/leadsync.db
ENABLE_TELEGRAM=false
```

Telegram notification is optional. If `ENABLE_TELEGRAM=false` or credentials are missing, LeadSync does not crash and records `notification_disabled` or `telegram_skipped` in the event log. Tests do not make real Telegram calls.

## CSV export

`GET /export/leads.csv` returns a UTF-8 CSV file with original and normalized fields:

- contact fields
- source
- service and city
- budget
- status
- quality score
- timestamps

This represents a safe local alternative to a Google Sheets-style workflow without requiring real Google API credentials.

## Tests

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m compileall app tests
.venv/bin/python -m pytest -q
make test
```

Covered checks include database initialization, seed data, page rendering, form intake, JSON webhook intake, invalid lead behavior, phone normalization, quality score, event creation, status updates, CSV export, Telegram disabled behavior, mocked notifier behavior, no placeholder filler copy, no raw template variables, no mojibake, and no tracked secrets.

## Portfolio limitations

This is a local v1 automation demo. It intentionally avoids auth, production deployment setup, Google Sheets API, background queues, and real external integrations beyond optional Telegram. The goal is to demonstrate practical backend automation, persistence, validation, observability, and a polished local operations UI.
