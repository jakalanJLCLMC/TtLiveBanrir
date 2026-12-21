# language: Python 3.11, file: senders.py, target: Termux/Linux
from db import connect, now
from security import hash_password, verify_password, gen_otp, hash_token, encrypt, decrypt
from sms import send_otp
from config import OTP_TTL_MINUTES

def _store_otp(target: str, purpose: str) -> str:
    code = gen_otp()
    conn = connect()
    conn.execute(
        "INSERT INTO otps (target, code_hash, purpose, expires_at, used, created_at) VALUES (?, ?, ?, ?, 0, ?)",
        (target, hash_token(code), purpose, now() + OTP_TTL_MINUTES * 60, now()),
    )
    conn.commit()
    conn.close()
    return code

def _consume_otp(target: str, purpose: str, code: str) -> bool:
    conn = connect()
    row = conn.execute(
        "SELECT id FROM otps WHERE target=? AND purpose=? AND used=0 AND expires_at > ? AND code_hash=? "
        "ORDER BY id DESC LIMIT 1",
        (target, purpose, now(), hash_token(code)),
    ).fetchone()
    if not row:
        conn.close()
        return False
    conn.execute("UPDATE otps SET used=1 WHERE id=?", (row["id"],))
    conn.commit()
    conn.close()
    return True

def register_sender(owner_id: int, phone: str | None = None, username: str | None = None,
                    email: str | None = None, password: str | None = None,
                    cookie: str | None = None, proxy: str | None = None,
                    geo: str = "id") -> int:
    if phone:
        code = _store_otp(phone, "sender_register")
        send_otp(phone, code, "sender_register")
        entered = input("  enter OTP: ").strip()
        if not _consume_otp(phone, "sender_register", entered):
            raise SystemExit("OTP invalid or expired")
    elif not cookie:
        raise SystemExit("butuh phone (OTP) atau cookie langsung")
    conn = connect()
    cur = conn.execute(
        "INSERT INTO senders (owner_id, username, phone, email, password_hash, cookie_enc, proxy, geo, active, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
        (owner_id, username, phone, email,
         hash_password(password) if password else None,
         encrypt(cookie) if cookie else "",
         proxy, geo, now()),
    )
    conn.commit()
    sid = cur.lastrowid
    conn.close()
    return sid

def login_sender(identifier: str, secret: str = "", use_otp: bool = False) -> int:
    conn = connect()
    row = conn.execute(
        "SELECT id, phone, password_hash FROM senders "
        "WHERE (phone=? OR email=? OR username=?) AND active=1",
        (identifier, identifier, identifier),
    ).fetchone()
    conn.close()
    if not row:
        raise SystemExit("sender not found or inactive")
    if use_otp:
        if not row["phone"]:
            raise SystemExit("sender has no phone for OTP")
        code = _store_otp(row["phone"], "sender_login")
        send_otp(row["phone"], code, "sender_login")
        entered = input("  enter OTP: ").strip()
        if not _consume_otp(row["phone"], "sender_login", entered):
            raise SystemExit("OTP invalid or expired")
        return row["id"]
    if not row["password_hash"] or not verify_password(secret, row["password_hash"]):
        raise SystemExit("sender login failed")
    return row["id"]

def list_senders(owner_id: int | None = None) -> list[dict]:
    conn = connect()
    if owner_id is not None:
        rows = conn.execute(
            "SELECT id, username, phone, email, geo, active, created_at, "
            "(cookie_enc != '') AS has_cookie FROM senders WHERE owner_id=? ORDER BY id",
            (owner_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, username, phone, email, geo, active, created_at, "
            "(cookie_enc != '') AS has_cookie FROM senders ORDER BY id"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_senders_for_flood() -> list[dict]:
    conn = connect()
    rows = conn.execute(
        "SELECT id, username, phone, cookie_enc, geo, proxy FROM senders WHERE active=1 AND cookie_enc != ''"
    ).fetchall()
    conn.close()
    out = []
    for r in rows:
        try:
            ck = decrypt(r["cookie_enc"])
        except Exception:
            continue
        out.append({"id": r["id"], "username": r["username"], "cookie": ck,
                    "geo": r["geo"], "proxy": r["proxy"]})
    return out

def remove_sender(sender_id: int):
    conn = connect()
    conn.execute("UPDATE senders SET active=0 WHERE id=?", (sender_id,))
    conn.commit()
    conn.close()
