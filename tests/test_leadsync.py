from pathlib import Path

from app.config import get_settings
from app.db import get_connection, initialize_database
from app.repository import list_events, list_leads
from app.services.exporter import leads_to_csv
from app.services.lead_processor import calculate_quality_score, normalize_and_validate, normalize_phone
from app.services.notifier import TelegramNotifier


MOJIBAKE_MARKERS = tuple(chr(codepoint) for codepoint in (0x00D0, 0x00D1, 0x00C2)) + (
    "\u0420\u045F",
    "\u0420\u045A",
    "\u0421\u0453",
)


def assert_no_mojibake(text: str) -> None:
    assert not any(marker in text for marker in MOJIBAKE_MARKERS)


def test_database_initializes_and_seeds_demo_leads(tmp_path, monkeypatch):
    db_path = tmp_path / "seed.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    settings = get_settings()
    initialize_database(settings.database_path)

    with get_connection(settings.database_path) as connection:
        leads = list_leads(connection)
        events = list_events(connection)

    assert db_path.exists()
    assert len(leads) >= 6
    assert any(lead["name"] == "Анна Смирнова" for lead in leads)
    assert events
    assert_no_mojibake(" ".join(str(value) for lead in leads for value in lead.values()))


def test_pages_render(client):
    expected = {
        "/": "Операционный центр заявок",
        "/leads": "Заявки и статусы обработки",
        "/leads/1": "Normalized record",
        "/intake": "Форма заявки",
        "/events": "Хронология обработки",
        "/integrations": "Каналы, экспорт и локальное хранение",
    }
    for path, marker in expected.items():
        response = client.get(path)
        assert response.status_code == 200
        assert marker in response.text
        assert_no_mojibake(response.text)


def test_rendered_html_is_clean(client):
    response = client.get("/")
    html = response.text.lower()
    filler_phrase = "lorem" + " ipsum"
    assert filler_phrase not in html
    assert "{{" not in response.text
    assert "{%" not in response.text
    assert "%}" not in response.text


def test_phone_normalization_works():
    assert normalize_phone("8 (999) 123-45-67") == "+7 999 123-45-67"
    assert normalize_phone("9991234567") == "+7 999 123-45-67"
    assert normalize_phone("+7 999 123-45-67") == "+7 999 123-45-67"


def test_quality_score_works():
    payload = {
        "phone": "+7 999 123-45-67",
        "email": "",
        "service_type": "Ремонт кухни",
        "city": "Москва",
        "budget": 350000,
        "message": "Нужен ремонт кухни под ключ",
    }
    assert calculate_quality_score(payload) == 100


def test_post_intake_creates_lead_and_events(client):
    response = client.post(
        "/intake",
        data={
            "name": "Виктория Белова",
            "phone": "89991234567",
            "email": "",
            "source": "website",
            "service_type": "Ремонт ванной",
            "city": "Москва",
            "budget": "240000",
            "message": "Нужно обновить ванную комнату под ключ.",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303

    listing = client.get("/leads", params={"q": "Виктория"})
    assert "Виктория Белова" in listing.text
    assert "+7 999 123-45-67" in listing.text


def test_json_webhook_creates_lead(client):
    response = client.post(
        "/api/leads",
        json={
            "name": "Артем Лебедев",
            "phone": "+7 926 500-18-20",
            "email": "artem@example.ru",
            "source": "ads",
            "service_type": "Ремонт комнаты",
            "city": "Москва",
            "budget": "190 000",
            "message": "Нужно сделать ремонт комнаты после протечки.",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["ok"] is True
    assert payload["lead"]["name"] == "Артем Лебедев"
    assert payload["notification"] == "skipped"


def test_invalid_lead_returns_validation_error_and_is_stored(client):
    response = client.post(
        "/api/leads",
        json={"name": "", "phone": "", "email": "", "source": "website", "message": "коротко"},
    )
    assert response.status_code == 400
    payload = response.json()
    assert payload["ok"] is False
    assert "name" in payload["errors"]
    assert "contact" in payload["errors"]
    assert payload["lead"]["status"] == "invalid"


def test_status_update_works(client):
    created = client.post(
        "/api/leads",
        json={
            "name": "Ольга Миронова",
            "phone": "+7 903 777-66-55",
            "source": "manual",
            "service_type": "Смета на ремонт",
            "city": "Москва",
            "budget": "300000",
            "message": "Просит смету на комплексный ремонт квартиры.",
        },
    ).json()
    response = client.post(
        f"/leads/{created['lead']['id']}/status",
        data={"status": "contacted"},
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["lead"]["status"] == "contacted"


def test_csv_export_returns_utf8_csv(client):
    response = client.get("/export/leads.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "name,phone,normalized_phone" in response.text
    assert "Анна Смирнова" in response.text


def test_exporter_outputs_expected_columns():
    csv_text = leads_to_csv([{"id": 1, "name": "Тест", "phone": "+7", "normalized_phone": "+7"}])
    assert csv_text.startswith("id,name,phone,normalized_phone")


def test_telegram_disabled_does_not_crash(monkeypatch):
    monkeypatch.setenv("ENABLE_TELEGRAM", "false")
    notifier = TelegramNotifier(get_settings())
    result = notifier.notify_new_lead(
        {
            "name": "Тест",
            "phone": "+7 999 000-00-00",
            "email": "",
            "source": "website",
            "service_type": "Ремонт",
            "city": "Москва",
            "budget": 1,
            "message": "Проверка отправки",
        }
    )
    assert result["status"] == "skipped"
    assert result["event_type"] == "notification_disabled"


def test_notifier_can_be_mocked(monkeypatch):
    monkeypatch.setenv("ENABLE_TELEGRAM", "true")
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("ADMIN_CHAT_ID", "123")
    calls = []

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout))
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    result = TelegramNotifier(get_settings()).notify_new_lead(
        {
            "name": "Тест",
            "phone": "+7 999 000-00-00",
            "email": "",
            "source": "website",
            "service_type": "Ремонт",
            "city": "Москва",
            "budget": 1,
            "message": "Проверка отправки",
        }
    )
    assert result["status"] == "sent"
    assert calls


def test_validation_normalizes_source_safely():
    result = normalize_and_validate({"name": "Анна", "email": "a@example.ru", "source": "unknown"}, default_source="webhook")
    assert result.normalized["source"] == "webhook"


def test_no_secrets_or_placeholders_in_tracked_files():
    case_root = Path(__file__).resolve().parents[1]
    ignored_parts = {".venv", "__pycache__", ".pytest_cache"}
    text = "\n".join(
        path.read_text(encoding="utf-8")
        for path in case_root.rglob("*")
        if path.is_file()
        and path.suffix in {".py", ".html", ".css", ".js", ".md", ".example", ".txt", ""}
        and not any(part in ignored_parts for part in path.parts)
    )
    filler_phrase = "lorem" + " ipsum"
    assert filler_phrase not in text.lower()
    fake_token_shape = "123456" + ":ABC"
    assert fake_token_shape not in text
    assert ("BOT_TOKEN" + "=test") not in text
