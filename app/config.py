"""Runtime configuration, read from environment variables (.env via compose)."""
import os
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo(os.environ.get("APP_TZ", "Asia/Dhaka"))
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
DB_PATH = Path(os.environ.get("DB_PATH", str(DATA_DIR / "kakara.db")))
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "/backups"))
STATIC_DIR = Path(os.environ.get("STATIC_DIR", str(Path(__file__).resolve().parent.parent / "static")))
SECRET_KEY = os.environ.get("SECRET_KEY", "")
COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
TRUST_PROXY = os.environ.get("TRUST_PROXY", "0") == "1"
SESSION_HOURS = 12
ADMIN_PASSWORD_FILE = Path(os.environ.get("ADMIN_PASSWORD_FILE", str(DATA_DIR / "ADMIN_PASSWORD.txt")))


def now() -> datetime:
    return datetime.now(TZ)


def today() -> str:
    return now().date().isoformat()


def iso_now() -> str:
    return now().isoformat(timespec="seconds")


def parse_date(s: str) -> date:
    return date.fromisoformat(s)
