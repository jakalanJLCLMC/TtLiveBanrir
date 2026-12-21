# language: Python 3.11, file: cli.py, target: Termux/Linux
import sys, os
from auth import (create_owner, login_owner, login_verified, current_session,
                  logout, create_verified, list_verified, revoke_verified)
from senders import (sign_up_phone, sign_in_password, add_cookie_sender,
                     list_senders, remove_sender, get_senders_for_flood)
from flooder import resolve_room, run_flood

BANNER = r"""
╔════════════════════════════════════════╗
║           J L C   B A N R I R          ║
║      TikTok Live Report — Terminal     ║
╚════════════════════════════════════════╝
"""

def _in(prompt: str, default: str = "") -> str:
    v = input(prompt).strip()
    return v if v else default

def clear():
    os.system("clear" if os.name == "posix" else "cls")

def header(sub: str = ""):
    clear()
    print(BANNER)
    if sub:
        print(f"  {sub}")
    print()

def first_run():
    header("First-time setup")
    print("  Buat akun owner. email + password disimpan lokal (SQLite), bukan di GitHub.\n")
    email = _in("  email owner   : ")
    pw = _in("  password owner: ")
    if not email or not pw:
        raise SystemExit("email dan password wajib diisi")
    create_owner(email, pw)
    print("\n  ✔ owner dibuat. login berikutnya pakai email + password ini.")
    input("\n  [Enter] lanjut...")

def add_sender_flow(owner_id: int):
    while True:
        header("Tambah Sender (Kontribusi)")
        print("  1. Sign Up  — nomor (Norway/ID/MY/US dll) + OTP TikTok real")
        print("  2. Sign In  — username/email + password TikTok")
        print("  3. Paste cookie TikTok langsung")
        print("  0. Kembali")
        c = _in("\n  > ")
        if c == "0":
            return
        if c == "1":
            phone = _in("  nomor (+47/+62/+60/+1...) : ")
            username = _in("  username tiktok            : ")
            pw = _in("  password tiktok (ops.)     : ")
            email = _in("  email (opsional)           : ")
            proxy = _in("  proxy (opsional)           : ")
            geo = _in("  geo [id/no/my/us]          : ", "no")
            ok, msg = sign_up_phone(owner_id, phone, username, pw, email, proxy, geo)
            print(f"\n  {'✔' if ok else '✘'} {msg}")
            if ok:
                print("  Terima kasih telah berkontribusi — sender masuk pool global.")
            input("\n  [Enter] lanjut...")
        elif c == "2":
            ident = _in("  username/email/nomor : ")
            pw = _in("  password TikTok      : ")
            proxy = _in("  proxy (opsional)     : ")
            geo = _in("  geo [id/no/my/us]    : ", "no")
            ok, msg = sign_in_password(owner_id, ident, pw, proxy, geo)
            print(f"\n  {'✔' if ok else '✘'} {msg}")
            input("\n  [Enter] lanjut...")
        elif c == "3":
            cookie = _in("  cookie (sessionid=...) : ")
            username = _in("  username (ops.)        : ")
            proxy = _in("  proxy (ops.)           : ")
            geo = _in("  geo                    : ", "id")
            ok, msg = add_cookie_sender(owner_id, cookie, username, proxy=proxy, geo=geo)
            print(f"\n  {'✔' if ok else '✘'} {msg}")
            input("\n  [Enter] lanjut...")

def start_ban_flow():
    header("Start Ban")
    url = _in("  URL live (https://www.tiktok.com/@user/live): ")
    if not url: return
    print("\n  [*] resolve room...")
    room = resolve_room(url)
    if not room:
        print("  ✘ live tidak ditemukan / offline.")
        input("\n  [Enter]..."); return
    print(f"  ✔ room_id={room['room_id']} streamer=@{room['unique_id']}")
    senders = get_senders_for_flood()
    if not senders:
        print("\n  ✘ belum ada sender dengan cookie. tambah dulu.")
        input("\n  [Enter]..."); return
    print(f"  [*] {len(senders)} sender aktif. mulai report (Ctrl+C stop)...\n")
    def on_update(st):
        print(f"  sent={st['sent']} ok={st['ok']} ign={st['ign']} 429={st['429']} err={st['err']}", end="\r")
    stats = run_flood(room, senders, on_update=on_update)
    print("\n\n  ✔ selesai:", stats)
    input("\n  [Enter]...")

def show_senders():
    header("Daftar Sender (Global)")
    rows = list_senders()
    if not rows:
        print("  (kosong)")
    for s in rows:
        print(f"  #{s['id']} by={s['owner_id']} user={s['username']} phone={s['phone']} "
              f"geo={s['geo']} cookie={'yes' if s['has_cookie'] else 'no'} active={s['active']}")
    input("\n  [Enter]...")

def owner_menu(sess: dict):
    while True:
        header(f"owner: {sess['email']}")
        print("  1. Start ban (input URL live)")
        print("  2. Tambah sender (kontribusi)")
        print("  3. Lihat sender (global)")
        print("  4. Hapus sender")
        print("  5. Buat verified key")
        print("  6. Lihat verified")
        print("  7. Cabut verified")
        print("  8. Logout")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1": start_ban_flow()
        elif c == "2": add_sender_flow(sess["user_id"])
        elif c == "3": show_senders()
        elif c == "4":
            sid = int(_in("  sender id: ", "0")); remove_sender(sid); print("  ✔ dihapus."); input("\n  [Enter]...")
        elif c == "5":
            uid, key = create_verified(sess["user_id"])
            header("Verified Key")
            print(f"  user_id : {uid}\n  KEY     : {key}\n\n  ⚠ tampil sekali.")
            input("\n  [Enter]...")
        elif c == "6":
            header("Daftar Verified")
            for v in list_verified():
                print(f"  #{v['id']} key={v['key_display']} active={v['active']}")
            input("\n  [Enter]...")
        elif c == "7":
            uid = int(_in("  verified id: ", "0")); revoke_verified(uid); print("  ✔ dicabut."); input("\n  [Enter]...")
        elif c == "8": logout(); return
        elif c == "q": sys.exit(0)

def verified_menu(sess: dict):
    while True:
        header(f"verified (id={sess['user_id']})")
        print("  1. Start ban (input URL live)")
        print("  2. Tambah sender (kontribusi)")
        print("  3. Lihat sender (global)")
        print("  4. Hapus sender")
        print("  5. Logout")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1": start_ban_flow()
        elif c == "2": add_sender_flow(sess["user_id"])
        elif c == "3": show_senders()
        elif c == "4":
            sid = int(_in("  sender id: ", "0")); remove_sender(sid); input("\n  [Enter]...")
        elif c == "5": logout(); return
        elif c == "q": sys.exit(0)

def main():
    while True:
        sess = current_session()
        if sess:
            if sess["role"] == "owner": owner_menu(sess)
            else: verified_menu(sess)
            return
        header("Login")
        print("  1. Owner login")
        print("  2. Verified login (session key)")
        print("  3. First-time setup (buat owner)")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1":
            try: login_owner(_in("  email: "), _in("  password: "))
            except SystemExit as e: print(f"  ✘ {e}"); input("\n  [Enter]...")
        elif c == "2":
            try: login_verified(_in("  session key: "))
            except SystemExit as e: print(f"  ✘ {e}"); input("\n  [Enter]...")
        elif c == "3": first_run()
        elif c == "q": return
        else: print("  ✘ salah"); input("  [Enter]...")
