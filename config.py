# language: Python 3.11, file: config.py, target: Termux/Linux
import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

DB_PATH = os.getenv("TTBAN_DB_PATH", str(BASE / "data" / "app.db"))
FERNET_KEY = os.getenv("TTBAN_FERNET_KEY", "")
SESSION_KEY_PREFIX = os.getenv("TTBAN_SESSION_KEY_PREFIX", "JLC")
SMS_PROVIDER = os.getenv("TTBAN_SMS_PROVIDER", "console")
SESSION_TTL_HOURS = int(os.getenv("TTBAN_SESSION_TTL_HOURS", "24"))
OTP_TTL_MINUTES = int(os.getenv("TTBAN_OTP_TTL_MINUTES", "5"))
SESSION_FILE = Path(os.path.expanduser("~/.ttban_session"))

def require_fernet() -> str:
    if not FERNET_KEY:
        raise SystemExit("TTBAN_FERNET_KEY missing")
    return FERNET_KEY
