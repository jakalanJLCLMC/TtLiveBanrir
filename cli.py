# language: Python 3.11, file: cli.py, target: Termux/Linux
import sys
from auth import (create_owner, login_owner, login_verified, current_session,
                  logout, create_verified, list_verified, revoke_verified)
from senders import register_sender, login_sender, list_senders, remove_sender

def _in(prompt: str, default: str = "") -> str:
    v = input(prompt).strip()
    return v if v else default

def first_run():
    print("=== First-time setup: create owner ===")
    email = _in("owner email: ")
    pw = _in("owner password: ")
    if not email or not pw:
        raise SystemExit("email and password required")
    create_owner(email, pw)
    print("owner created.")

def add_sender_flow(owner_id: int):
    print("1. register new sender (phone + OTP)")
    print("2. login existing sender")
    c = _in("> ")
    if c == "1":
        phone = _in("phone (e.g. +47...): ")
        username = _in("tiktok username: ")
        email = _in("email (optional): ")
        pw = _in("sender password (optional): ")
        cookie = _in("tiktok cookie (optional): ")
        proxy = _in("proxy (optional): ")
        geo = _in("geo [id/no]: ", "id")
        sid = register_sender(owner_id, phone, username or None, email or None,
                              pw or None, cookie or None, proxy or None, geo)
        print(f"sender added (id={sid})")
    elif c == "2":
        ident = _in("phone/email/username: ")
        mode = _in("auth by [p]assword or [o]tp: ", "p").lower()
        if mode.startswith("o"):
            login_sender(ident, "", use_otp=True)
        else:
            login_sender(ident, _in("password: "), use_otp=False)
        print("sender authenticated.")
    else:
        print("bad choice")

def owner_menu(sess: dict):
    while True:
        print(f"\n=== owner: {sess['email']} ===")
        print("1. create verified user (session key)")
        print("2. list verified users")
        print("3. revoke verified user")
        print("4. add sender")
        print("5. list senders")
        print("6. remove sender")
        print("7. logout")
        print("q. quit")
        c = _in("> ")
        if c == "1":
            uid, key = create_verified(sess["user_id"])
            print(f"\nverified user created (id={uid})")
            print(f"SESSION KEY (shown once, save it): {key}\n")
        elif c == "2":
            for v in list_verified():
                print(f"  id={v['id']}  key={v['key_display']}  active={v['active']}  created={v['created_at']}")
        elif c == "3":
            uid = int(_in("user id: ", "0"))
            revoke_verified(uid)
            print("revoked.")
        elif c == "4":
            add_sender_flow(sess["user_id"])
        elif c == "5":
            for s in list_senders():
                print(f"  id={s['id']}  user={s['username']}  phone={s['phone']}  geo={s['geo']}  cookie={'yes' if s['has_cookie'] else 'no'}  active={s['active']}")
        elif c == "6":
            sid = int(_in("sender id: ", "0"))
            remove_sender(sid)
            print("removed.")
        elif c == "7":
            logout()
            print("logged out.")
            return
        elif c == "q":
            sys.exit(0)

def verified_menu(sess: dict):
    while True:
        print(f"\n=== verified user (id={sess['user_id']}) ===")
        print("1. add sender")
        print("2. list senders")
        print("3. remove sender")
        print("4. logout")
        print("q. quit")
        c = _in("> ")
        if c == "1":
            add_sender_flow(sess["user_id"])
        elif c == "2":
            for s in list_senders(sess["user_id"]):
                print(f"  id={s['id']}  user={s['username']}  phone={s['phone']}  geo={s['geo']}  cookie={'yes' if s['has_cookie'] else 'no'}  active={s['active']}")
        elif c == "3":
            sid = int(_in("sender id: ", "0"))
            remove_sender(sid)
            print("removed.")
        elif c == "4":
            logout()
            print("logged out.")
            return
        elif c == "q":
            sys.exit(0)

def main():
    while True:
        sess = current_session()
        if sess:
            if sess["role"] == "owner":
                owner_menu(sess)
            else:
                verified_menu(sess)
            return
        print("\n=== TikTok Report Ban — CLI ===")
        print("1. owner login")
        print("2. verified login (session key)")
        print("3. first-time setup (create owner)")
        print("q. quit")
        c = _in("> ")
        if c == "1":
            login_owner(_in("email: "), _in("password: "))
        elif c == "2":
            login_verified(_in("session key: "))
        elif c == "3":
            first_run()
        elif c == "q":
            return
        else:
            print("bad choice")
