# language: Python 3.11, file: cli.py, target: Termux/Linux
import sys, os
from auth import (create_owner, login_owner, login_verified, current_session,
                  logout, create_verified, list_verified, revoke_verified)
from senders import (register_sender, login_sender, list_senders, remove_sender,
                     get_senders_for_flood)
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
    header("Tambah Sender")
    print("  Setiap sender yang berkontribusi = report makin kuat.")
    print("  Isi phone kalau mau OTP, atau kosongin phone dan tempel cookie langsung.\n")
    phone    = _in("  nomor telepon (+47...) : ")
    username = _in("  username tiktok        : ")
    email    = _in("  email (opsional)       : ")
    pw       = _in("  password sender (ops.) : ")
    cookie   = _in("  cookie tiktok (ops.)   : ")
    proxy    = _in("  proxy (opsional)       : ")
    geo      = _in("  geo [id/no]            : ", "id")
    sid = register_sender(owner_id, phone or None, username or None, email or None,
                          pw or None, cookie or None, proxy or None, geo)
    print(f"\n  ✔ sender #{sid} ditambahkan.")
    print("  Terima kasih telah berkontribusi — tiap sender bikin ban makin efektif.")
    input("\n  [Enter] lanjut...")

def start_ban_flow():
    header("Start Ban")
    url = _in("  URL live (https://www.tiktok.com/@user/live): ")
    if not url:
        return
    print("\n  [*] resolve room...")
    room = resolve_room(url)
    if not room:
        print("  ✘ live tidak ditemukan / sedang offline.")
        input("\n  [Enter] lanjut...")
        return
    print(f"  ✔ room_id={room['room_id']}  streamer=@{room['unique_id']}  title={room['title']!r}")
    senders = get_senders_for_flood()
    if not senders:
        print("\n  ✘ belum ada sender dengan cookie. tambah dulu lewat menu 'Tambah Sender'.")
        input("\n  [Enter] lanjut...")
        return
    print(f"  [*] {len(senders)} sender aktif. mulai report (Ctrl+C untuk stop)...\n")

    def on_update(st):
        print(f"  sent={st['sent']}  ok={st['ok']}  ign={st['ign']}  429={st['429']}  err={st['err']}", end="\r")

    stats = run_flood(room, senders, on_update=on_update)
    print("\n\n  ✔ selesai. stats:", stats)
    input("\n  [Enter] lanjut...")

def owner_menu(sess: dict):
    while True:
        header(f"owner: {sess['email']}")
        print("  1. Start ban (input URL live)")
        print("  2. Tambah sender (kontribusi)")
        print("  3. Lihat sender")
        print("  4. Hapus sender")
        print("  5. Buat verified key")
        print("  6. Lihat verified")
        print("  7. Cabut verified")
        print("  8. Logout")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1":
            start_ban_flow()
        elif c == "2":
            add_sender_flow(sess["user_id"])
        elif c == "3":
            header("Daftar Sender")
            rows = list_senders()
            if not rows:
                print("  (kosong)")
            for s in rows:
                print(f"  #{s['id']}  user={s['username']}  phone={s['phone']}  geo={s['geo']}  cookie={'yes' if s['has_cookie'] else 'no'}  active={s['active']}")
            input("\n  [Enter] lanjut...")
        elif c == "4":
            sid = int(_in("  sender id: ", "0"))
            remove_sender(sid)
            print("  ✔ dihapus.")
            input("\n  [Enter] lanjut...")
        elif c == "5":
            uid, key = create_verified(sess["user_id"])
            header("Verified Key")
            print(f"  user_id : {uid}")
            print(f"  KEY     : {key}")
            print("\n  ⚠ key cuma tampil sekali — simpan sekarang.")
            input("\n  [Enter] lanjut...")
        elif c == "6":
            header("Daftar Verified")
            for v in list_verified():
                print(f"  #{v['id']}  key={v['key_display']}  active={v['active']}")
            input("\n  [Enter] lanjut...")
        elif c == "7":
            uid = int(_in("  verified id: ", "0"))
            revoke_verified(uid)
            print("  ✔ dicabut.")
            input("\n  [Enter] lanjut...")
        elif c == "8":
            logout()
            return
        elif c == "q":
            sys.exit(0)

def verified_menu(sess: dict):
    while True:
        header(f"verified (id={sess['user_id']})")
        print("  1. Start ban (input URL live)")
        print("  2. Tambah sender (kontribusi)")
        print("  3. Lihat sender")
        print("  4. Hapus sender")
        print("  5. Logout")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1":
            start_ban_flow()
        elif c == "2":
            add_sender_flow(sess["user_id"])
        elif c == "3":
            header("Daftar Sender")
            for s in list_senders(sess["user_id"]):
                print(f"  #{s['id']}  user={s['username']}  phone={s['phone']}  geo={s['geo']}  cookie={'yes' if s['has_cookie'] else 'no'}")
            input("\n  [Enter] lanjut...")
        elif c == "4":
            sid = int(_in("  sender id: ", "0"))
            remove_sender(sid)
            input("\n  [Enter] lanjut...")
        elif c == "5":
            logout()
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
        header("Login")
        print("  1. Owner login (email + password)")
        print("  2. Verified login (session key)")
        print("  3. First-time setup (buat owner)")
        print("  q. Keluar")
        c = _in("\n  > ")
        if c == "1":
            try:
                login_owner(_in("  email: "), _in("  password: "))
            except SystemExit as e:
                print(f"  ✘ {e}"); input("\n  [Enter]...")
        elif c == "2":
            try:
                login_verified(_in("  session key: "))
            except SystemExit as e:
                print(f"  ✘ {e}"); input("\n  [Enter]...")
        elif c == "3":
            first_run()
        elif c == "q":
            return
        else:
            print("  ✘ pilihan salah"); input("  [Enter]...")
