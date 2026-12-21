# language: Python 3.11, file: auth.py, target: Termux/Linux
import os
from db import connect, now
from security import (hash_password, verify_password, gen_session_key,
                      hash_session_key, gen_token, hash_token)
from config import SESSION_TTL_HOURS, SESSION_FILE

def create_owner(email: str, password: str) -> int:
    conn = connect()
    if conn.execute("SELECT 1 FROM users WHERE role='owner'").fetchone():
        conn.close()
        raise SystemExit("owner already exists")
    cur = conn.execute(
        "INSERT INTO users (role, email, password_hash, created_at) VALUES ('owner', ?, ?, ?)",
        (email, hash_password(password), now()),
    )
    conn.commit()
    uid = cur.lastrowid
    conn.close()
    return uid

def login_owner(email: str, password: str) -> str:
    conn = connect()
    row = conn.execute(
        "SELECT id, password_hash, active FROM users WHERE role='owner' AND email=?",
        (email,),
    ).fetchone()
    conn.close()
    if not row or not row["active"] or not verify_password(password, row["password_hash"]):
        raise SystemExit("owner login failed")
    return _issue_session(row["id"])

def login_verified(key_plain: str) -> str:
    conn = connect()
    kh = hash_session_key(key_plain.strip().upper())
    row = conn.execute(
        "SELECT vk.user_id, vk.active AS kactive, u.active AS uactive "
        "FROM verified_keys vk JOIN users u ON u.id = vk.user_id WHERE vk.key_hash=?",
        (kh,),
    ).fetchone()
    conn.close()
    if not row or not row["kactive"] or not row["uactive"]:
        raise SystemExit("session key invalid or revoked")
    return _issue_session(row["user_id"])

def _issue_session(user_id: int) -> str:
    t = gen_token()
    conn = connect()
    conn.execute(
        "INSERT INTO sessions (user_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (user_id, hash_token(t), now(), now() + SESSION_TTL_HOURS * 3600),
    )
    conn.commit()
    conn.close()
    SESSION_FILE.write_text(t)
    try:
        os.chmod(SESSION_FILE, 0o600)
    except Exception:
        pass
    return t

def current_session() -> dict | None:
    if not SESSION_FILE.exists():
        return None
    t = SESSION_FILE.read_text().strip()
    if not t:
        return None
    conn = connect()
    row = conn.execute(
        "SELECT s.user_id, u.role, u.email FROM sessions s JOIN users u ON u.id = s.user_id "
        "WHERE s.token_hash=? AND s.expires_at > ?",
        (hash_token(t), now()),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {"user_id": row["user_id"], "role": row["role"], "email": row["email"]}

def logout():
    if SESSION_FILE.exists():
        t = SESSION_FILE.read_text().strip()
        conn = connect()
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (hash_token(t),))
        conn.commit()
        conn.close()
        SESSION_FILE.unlink(missing_ok=True)

def create_verified(owner_id: int) -> tuple[int, str]:
    plain = gen_session_key()
    kh = hash_session_key(plain)
    conn = connect()
    cur = conn.execute(
        "INSERT INTO users (role, active, created_at) VALUES ('verified', 1, ?)", (now(),)
    )
    uid = cur.lastrowid
    conn.execute(
        "INSERT INTO verified_keys (user_id, key_hash, key_display, created_at) VALUES (?, ?, ?, ?)",
        (uid, kh, plain, now()),
    )
    conn.commit()
    conn.close()
    return uid, plain

def list_verified() -> list[dict]:
    conn = connect()
    rows = conn.execute(
        "SELECT u.id, vk.key_display, vk.active, vk.created_at, vk.revoked_at "
        "FROM users u JOIN verified_keys vk ON vk.user_id = u.id "
        "WHERE u.role='verified' ORDER BY u.id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def revoke_verified(user_id: int):
    conn = connect()
    conn.execute("UPDATE users SET active=0 WHERE id=? AND role='verified'", (user_id,))
    conn.execute("UPDATE verified_keys SET active=0, revoked_at=? WHERE user_id=?", (now(), user_id))
    conn.commit()
    conn.close()
