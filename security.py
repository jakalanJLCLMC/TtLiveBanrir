# language: Python 3.11, file: security.py, target: Termux/Linux
import bcrypt, secrets, hashlib, string
from config import SESSION_KEY_PREFIX, require_fernet
from cryptography.fernet import Fernet

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()

def verify_password(pw: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), h.encode())
    except Exception:
        return False

def gen_session_key(prefix: str = None) -> str:
    p = (prefix or SESSION_KEY_PREFIX).upper()
    a = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(5))
    b = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(4))
    return f"{p}-{a}-{b}"

def hash_session_key(plain: str) -> str:
    return hashlib.sha256(plain.encode()).hexdigest()

def gen_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)

def hash_token(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()

def gen_otp(digits: int = 6) -> str:
    return "".join(secrets.choice(string.digits) for _ in range(digits))

_f = None
def _fernet() -> Fernet:
    global _f
    if _f is None:
        _f = Fernet(require_fernet())
    return _f

def encrypt(s: str) -> str:
    return _f().encrypt(s.encode()).decode() if s else ""

def decrypt(s: str) -> str:
    return _f().decrypt(s.encode()).decode() if s else ""
