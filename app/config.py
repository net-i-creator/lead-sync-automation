import os
from dataclasses import dataclass
from pathlib import Path


CASE_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    app_name: str = "LeadSync Automation"
    debug: bool = False
    database_path: Path = CASE_ROOT / "data" / "leadsync.db"
    bot_token: str = ""
    admin_chat_id: str = ""
    enable_telegram: bool = False


def load_local_env(env_path: Path = CASE_ROOT / ".env") -> None:
    if not env_path.exists():
        return

    for line_number, raw_line in enumerate(env_path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise RuntimeError(f"Некорректная строка .env #{line_number}: ожидался формат KEY=VALUE.")
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise RuntimeError(f"Некорректная строка .env #{line_number}: имя переменной пустое.")
        os.environ.setdefault(key, value.strip().strip('"').strip("'"))


def database_path_from_url(value: str) -> Path:
    if value.startswith("sqlite:///"):
        raw_path = value.removeprefix("sqlite:///")
        path = Path(raw_path)
    else:
        path = Path(value)

    if not path.is_absolute():
        path = CASE_ROOT / path
    return path


def get_settings() -> Settings:
    load_local_env()
    database_value = os.getenv("LEADSYNC_DATABASE_PATH") or os.getenv("DATABASE_URL", "sqlite:///data/leadsync.db")
    return Settings(
        debug=os.getenv("LEADSYNC_DEBUG", "false").lower() == "true",
        database_path=database_path_from_url(database_value),
        bot_token=os.getenv("BOT_TOKEN", "").strip(),
        admin_chat_id=os.getenv("ADMIN_CHAT_ID", "").strip(),
        enable_telegram=os.getenv("ENABLE_TELEGRAM", "false").lower() in ("1", "true", "yes", "on"),
    )
