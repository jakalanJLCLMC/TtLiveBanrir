# language: Python 3.11, file: security.py, target: Termux/Linux
# pure stdlib: no bcrypt, no cryptography compile
import secrets, hashlib, hmac, base64, string
from config import SESSION_KEY_PREFIX, require_fernet

def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000, dklen=32)
    return "pbkdf2$" + salt.hex() + "$" + dk.hex()

def verify_password(pw: str, h: str) -> bool:
    try:
        _, salt_hex, dk_hex = h.split("$")
        salt = bytes.fromhex(salt_hex)
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000, dklen=32)
        return secrets.compare_digest(dk.hex(), dk_hex)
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

def _key_bytes() -> bytes:
    return hashlib.sha256(require_fernet().encode()).digest()

def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])

def encrypt(s: str) -> str:
    if not s:
        return ""
    key = _key_bytes()
    nonce = secrets.token_bytes(16)
    data = s.encode()
    ks = _keystream(key, nonce, len(data))
    ct = bytes(a ^ b for a, b in zip(data, ks))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + ct + tag).decode()

def decrypt(s: str) -> str:
    if not s:
        return ""
    raw = base64.urlsafe_b64decode(s.encode())
    nonce, ct, tag = raw[:16], raw[16:-32], raw[-32:]
    key = _key_bytes()
    expect = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expect):
        raise ValueError("bad ciphertext")
    ks = _keystream(key, nonce, len(ct))
    return bytes(a ^ b for a, b in zip(ct, ks)).decode()
