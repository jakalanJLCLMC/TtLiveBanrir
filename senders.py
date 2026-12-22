# language: Python 3.11, file: senders.py, target: Termux/Linux
from db import connect, now
from security import encrypt, decrypt
from tiktok_login import login_password

def _upsert_sender(owner_id: int, username=None, phone=None, email=None,
                   password=None, cookie=None, proxy=None, geo="id") -> int:
    conn = connect()
    row = None
    if username:
        row = conn.execute("SELECT id FROM senders WHERE username=?", (username,)).fetchone()
    if not row and phone:
        row = conn.execute("SELECT id FROM senders WHERE phone=?", (phone,)).fetchone()
    if not row and email:
        row = conn.execute("SELECT id FROM senders WHERE email=?", (email,)).fetchone()
    pw_enc = encrypt(password) if password else None
    ck_enc = encrypt(cookie) if cookie else None
    if row:
        conn.execute(
            "UPDATE senders SET owner_id=?, username=COALESCE(?,username), phone=COALESCE(?,phone), "
            "email=COALESCE(?,email), password_enc=COALESCE(?,password_enc), "
            "cookie_enc=COALESCE(?,cookie_enc), proxy=COALESCE(?,proxy), geo=?, active=1 WHERE id=?",
            (owner_id, username, phone, email, pw_enc, ck_enc, proxy, geo, row["id"]),
        )
        sid = row["id"]
    else:
        cur = conn.execute(
            "INSERT INTO senders (owner_id, username, phone, email, password_enc, cookie_enc, proxy, geo, active, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (owner_id, username, phone, email, pw_enc, ck_enc, proxy, geo, now()),
        )
        sid = cur.lastrowid
    conn.commit()
    conn.close()
    return sid

def sign_in_password(owner_id: int, identifier: str, password: str,
                     proxy: str = "", geo: str = "id"):
    if not identifier or not password:
        return False, "identifier dan password TikTok wajib"
    ok, res = login_password(identifier, password, proxy or None)
    if not ok:
        return False, f"login TikTok gagal: {res}"
    is_phone = identifier.startswith("+")
    sid = _upsert_sender(owner_id,
                         username=None if is_phone else identifier,
                         phone=identifier if is_phone else None,
                         email=identifier if "@" in identifier else None,
                         password=password, cookie=res,
                         proxy=proxy or None, geo=geo)
    return True, f"sender #{sid} login + cookie TikTok tersimpan"

def add_cookie_sender(owner_id: int, cookie: str, username: str = "",
                      phone: str = "", email: str = "", proxy: str = "",
                      geo: str = "id"):
    if "sessionid=" not in cookie:
        return False, "cookie harus berisi sessionid=..."
    sid = _upsert_sender(owner_id, username=username or None, phone=phone or None,
                         email=email or None, cookie=cookie,
                         proxy=proxy or None, geo=geo)
    return True, f"sender #{sid} ditambah via cookie"

def list_senders() -> list[dict]:
    conn = connect()
    rows = conn.execute(
        "SELECT id, owner_id, username, phone, email, geo, proxy, active, created_at, "
        "(cookie_enc != '' AND cookie_enc IS NOT NULL) AS has_cookie "
        "FROM senders ORDER BY id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_senders_for_flood() -> list[dict]:
    conn = connect()
    rows = conn.execute(
        "SELECT id, username, phone, cookie_enc, geo, proxy "
        "FROM senders WHERE active=1 AND cookie_enc IS NOT NULL AND cookie_enc != ''"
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
