# language: Python 3.11, file: config.py, target: Termux/Linux
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent

def _load_env(path: Path) -> dict:
    env = {}
    if not path.exists():
        return env
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env

_env = _load_env(BASE / ".env")

def _get(key: str, default: str = "") -> str:
    return os.getenv(key) or _env.get(key) or default

DB_PATH = _get("TTBAN_DB_PATH", str(BASE / "data" / "app.db"))
FERNET_KEY = _get("TTBAN_FERNET_KEY", "")
SESSION_KEY_PREFIX = _get("TTBAN_SESSION_KEY_PREFIX", "JLC")
SMS_PROVIDER = _get("TTBAN_SMS_PROVIDER", "console")
SESSION_TTL_HOURS = int(_get("TTBAN_SESSION_TTL_HOURS", "24"))
OTP_TTL_MINUTES = int(_get("TTBAN_OTP_TTL_MINUTES", "5"))
SESSION_FILE = Path(os.path.expanduser("~/.ttban_session"))

def require_fernet() -> str:
    if not FERNET_KEY:
        raise SystemExit("TTBAN_FERNET_KEY missing in .env")
    return FERNET_KEY
