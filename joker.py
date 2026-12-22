# language: Python 3.11, file: joker.py, target: Termux/Linux
import os, sys, re, json, time, random, string, threading, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from tiktok_sign import sign as tt_sign

BASE = Path(__file__).resolve().parent
ACCOUNTS_FILE = BASE / "accounts.json"
PROXIES_FILE = BASE / "proxies.txt"
TARGETS_FILE = BASE / "targets.json"

LIVE_PAGE = "https://www.tiktok.com/@{uid}/live"
API_LIVE_USER = "https://www.tiktok.com/api-live/user/room/?aid=1988&sourceType=54&uniqueId={uid}"
WEBCAST_INFO = "https://webcast.tiktok.com/webcast/room/info_by_user/?unique_id={uid}&aid=1988"
WEB_REPORT = "https://www.tiktok.com/api/live/report/"

REASONS = {204: "Engagement", 209: "Scams / Fraud", 203: "Harassment", 202: "Violence",
           201: "Illegal", 205: "Minor", 206: "Adult"}

PARALLEL_PER_ACCOUNT = 1
DELAY_RANGE = (1.5, 3.0)
TIMEOUT_PROXY = 5
TIMEOUT_DIRECT = 12

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
]

# ---------- proxy health ----------
_bad = set()
_bad_lock = threading.Lock()

def pick_proxy(proxies):
    if not proxies:
        return None
    with _bad_lock:
        avail = [p for p in proxies if p not in _bad]
    return random.choice(avail) if avail else None

def mark_bad(proxy):
    if proxy:
        with _bad_lock:
            _bad.add(proxy)

def alive_count(proxies):
    with _bad_lock:
        return sum(1 for p in proxies if p not in _bad)

def _opener(proxy):
    if proxy:
        return urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()

def _http(url, method="GET", body=None, headers=None, proxy=None, timeout=12):
    headers = headers or {}
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with _opener(proxy).open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, f"CONN_ERR: {e}"

def clear():
    os.system("clear" if os.name == "posix" else "cls")

def banner():
    print(r"""
╔════════════════════════════════════════════════════════╗
║   J L C  B A N R I R  —  TIKTOK LIVE REPORTER          ║
║   Input URL  →  Scrape Room  →  Report                 ║
║   Filter: OFF | Tanpa henti | Ctrl+C stop              ║
╚════════════════════════════════════════════════════════╝
""")

def load_accounts():
    if not ACCOUNTS_FILE.exists():
        return [{"device_id": "056007", "user_id": "0"}]
    return json.loads(ACCOUNTS_FILE.read_text()).get("accounts", [])

def load_proxies():
    if not PROXIES_FILE.exists():
        return []
    out = []
    for line in PROXIES_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "://" not in line:
            line = "http://" + line
        out.append(line)
    return out

def load_targets():
    if not TARGETS_FILE.exists():
        return []
    try:
        return json.loads(TARGETS_FILE.read_text())
    except Exception:
        return []

def save_targets(targets):
    TARGETS_FILE.write_text(json.dumps(targets, indent=2))

def _valid_rid(v):
    s = str(v)
    return s.isdigit() and 15 <= len(s) <= 22

def _find_room_id(obj):
    if isinstance(obj, dict):
        for k in ("roomId", "room_id", "id_str", "roomIdStr"):
            v = obj.get(k)
            if v is not None and _valid_rid(v):
                return str(v)
        for k in ("room", "liveRoom", "roomInfo", "room_data"):
            v = obj.get(k)
            if isinstance(v, dict):
                for kk in ("id", "id_str", "roomId", "room_id"):
                    vv = v.get(kk)
                    if vv is not None and _valid_rid(vv):
                        return str(vv)
        for v in obj.values():
            r = _find_room_id(v)
            if r: return r
    elif isinstance(obj, list):
        for item in obj:
            r = _find_room_id(item)
            if r: return r
    return None

def _regex_room_id(text):
    if not text: return None
    for p in (r'"roomId"\s*:\s*"?(\d{15,22})"?', r'"room_id"\s*:\s*"?(\d{15,22})"?',
              r'\\"roomId\\"\s*:\s*\\"(\d{15,22})\\"', r'"id_str"\s*:\s*"(\d{15,22})"'):
        m = re.search(p, text)
        if m: return m.group(1)
    return None

def _follow(url, hops=6):
    u = url.strip()
    ua = random.choice(UA_POOL)
    for _ in range(hops):
        req = urllib.request.Request(u, method="GET", headers={
            "User-Agent": ua, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
            "Referer": "https://www.tiktok.com/"})
        try:
            with _opener(None).open(req, timeout=12) as r:
                return r.geturl(), r.read(400000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if hasattr(e, "headers") else None
            if loc:
                u = loc; continue
            return u, ""
        except Exception:
            return u, ""
    return u, ""

def _extract_uid(text):
    if not text: return None
    for p in (r"tiktok\.com/@([\w.\-]+)", r"vt\.tiktok\.com/@([\w.\-]+)",
              r"m\.tiktok\.com/@([\w.\-]+)", r"uniqueId=([\w.\-]+)",
              r'property="og:url"\s+content="[^"]*@([\w.\-]+)',
              r'"uniqueId"\s*:\s*"([\w.\-]+)"'):
        m = re.search(p, text)
        if m: return m.group(1).strip().lstrip("@")
    return None

def resolve_room(url_or_uid):
    raw = url_or_uid.strip()
    html_cache, final_url = "", ""
    if raw.startswith("@"):
        uid = raw.lstrip("@").strip()
    elif raw.startswith("http"):
        uid = _extract_uid(raw)
        if not uid:
            print("[*] short link -> follow redirect...")
            final_url, html_cache = _follow(raw)
            print(f"[*] final url: {final_url[:160]}")
            uid = _extract_uid(final_url) or _extract_uid(html_cache)
    else:
        uid = raw.split("?")[0].lstrip("@").strip()

    if not uid:
        print("[x] username tidak ketemu.")
        return None
    print(f"[*] unique_id: @{uid}")

    room_id = _regex_room_id(html_cache)
    title = ""
    if not room_id:
        st, body = _http(API_LIVE_USER.format(uid=uid), headers={
            "User-Agent": random.choice(UA_POOL),
            "Referer": f"https://www.tiktok.com/@{uid}/live",
            "Accept": "application/json, text/plain, */*"})
        print(f"[*] api-live/user/room HTTP {st}")
        if st == 200:
            try: room_id = _find_room_id(json.loads(body)) or _regex_room_id(body)
            except Exception: room_id = _regex_room_id(body)
    if not room_id:
        st, body = _http(WEBCAST_INFO.format(uid=uid), headers={
            "User-Agent": random.choice(UA_POOL),
            "Referer": "https://www.tiktok.com/",
            "Accept": "application/json, text/plain, */*"})
        print(f"[*] webcast info_by_user HTTP {st}")
        if st == 200:
            try: room_id = _find_room_id(json.loads(body)) or _regex_room_id(body)
            except Exception: room_id = _regex_room_id(body)
    if not room_id:
        st, page = _http(LIVE_PAGE.format(uid=uid), headers={
            "User-Agent": random.choice(UA_POOL),
            "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
            "Referer": "https://www.tiktok.com/"})
        print(f"[*] live page HTTP {st}")
        if st == 200: room_id = _regex_room_id(page)
    if not room_id:
        print("[x] room_id tidak ketemu — live offline / region blok.")
        return None
    m = re.search(r'"title"\s*:\s*"([^"]{1,120})"', html_cache or "")
    if m: title = m.group(1)
    return {"unique_id": uid, "room_id": str(room_id), "title": title}

def _ms107():
    return "".join(random.choice(string.ascii_letters + string.digits + "-_") for _ in range(107))

def report_once(room_id, account, proxies, reason_code):
    ua = random.choice(UA_POOL)
    proxy = pick_proxy(proxies)
    base = [
        ("room_id", str(room_id)),
        ("reason", str(reason_code)),
        ("reporter_user_id", str(account.get("user_id", "0"))),
        ("device_id", str(account.get("device_id", ""))),
        ("aid", "1988"),
        ("app_name", "webcast"),
    ]
    try:
        sq, sh = tt_sign(base, ua, ms_token=_ms107())
    except Exception as e:
        return "ERROR", -1, 0, proxy, account.get("device_id", ""), -1, None, f"SIGN_ERR: {e}"

    headers = {
        "User-Agent": ua,
        "Referer": "https://www.tiktok.com/",
        "Origin": "https://www.tiktok.com",
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    }
    if isinstance(sh, dict):
        for k, v in sh.items():
            headers[str(k)] = str(v)

    timeout = TIMEOUT_PROXY if proxy else TIMEOUT_DIRECT
    t0 = time.time()
    status, body = _http(f"{WEB_REPORT}?{sq}", method="POST", body=b"", headers=headers, proxy=proxy, timeout=timeout)
    ms = int((time.time() - t0) * 1000)

    verdict, code, need_cap, snippet = "ERROR", -1, None, ""
    if status == 200:
        try:
            j = json.loads(body)
            code = j.get("status_code", -1)
            need_cap = (j.get("data") or {}).get("need_captcha", None)
            msg = j.get("status_msg", "")
            if code == 0 and not need_cap and "match" not in msg.lower():
                verdict = "ACCEPTED"
            else:
                verdict = "REJECTED"
        except Exception:
            verdict = "REJECTED"
    elif status == 429:
        verdict = "RATE_LIMITED"
    elif status == -1 and proxy:
        mark_bad(proxy)

    if verdict != "ACCEPTED":
        snippet = (body or "").replace("\n", " ")[:200]
    return verdict, status, ms, proxy, account.get("device_id", ""), code, need_cap, snippet

def attack_target(target, reason_code, rounds=1):
    accounts = load_accounts()
    proxies = load_proxies()
    room_id = target["room_id"]
    stats = {"total": 0, "accepted": 0, "rejected": 0, "rate": 0, "error": 0}
    lock = threading.Lock()
    stop = threading.Event()
    t_start = time.time()

    def worker(acc):
        while not stop.is_set():
            with lock:
                if rounds > 0 and stats["total"] >= rounds * len(accounts) * PARALLEL_PER_ACCOUNT:
                    stop.set(); return
            v, st, ms, proxy, dev, code, cap, snip = report_once(room_id, acc, proxies, reason_code)
            with lock:
                stats["total"] += 1
                if v == "ACCEPTED": stats["accepted"] += 1
                elif v == "REJECTED": stats["rejected"] += 1
                elif v == "RATE_LIMITED": stats["rate"] += 1
                else: stats["error"] += 1
                p = (proxy or "direct").replace("http://", "").split("@")[-1]
                print(f"[{v}] HTTP={st} {ms}ms dev={dev} reason={reason_code} proxy={p} code={code} cap={cap}")
                if snip: print(f"    body: {snip}")
            time.sleep(random.uniform(*DELAY_RANGE))

    threads = []
    for acc in accounts:
        for _ in range(PARALLEL_PER_ACCOUNT):
            t = threading.Thread(target=worker, args=(acc,), daemon=True)
            t.start(); threads.append(t)
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(0.5)
    except KeyboardInterrupt:
        stop.set()

    dur = int(time.time() - t_start)
    print("\n" + "─" * 50 + "\nRINGKASAN SESI\n" + "─" * 50)
    print(f"Total report : {stats['total']}\nAccepted     : {stats['accepted']}\nRejected     : {stats['rejected']}")
    print(f"RateLimited  : {stats['rate']}\nError        : {stats['error']}")
    print(f"Proxies alive: {alive_count(proxies)}/{len(proxies)}")
    print(f"Durasi       : {dur}s")
    print("─" * 50)

def menu():
    while True:
        clear(); banner()
        print("MENU")
        print("  1. Tambah target Live (Link / @username)")
        print("  2. Lihat target list")
        print("  3. Mulai attack report")
        print("  4. Hapus target tertentu")
        print("  5. Reset semua target & statistik")
        print("  6. Keluar")
        c = input("\nPilih [1-6]: ").strip()
        if c == "1":
            raw = input("URL / @username: ").strip()
            if not raw: continue
            print("[*] Resolve room...")
            r = resolve_room(raw)
            if not r:
                print("[x] live tidak ditemukan / offline.")
                input("\n[Enter]..."); continue
            targets = load_targets(); targets.append(r); save_targets(targets)
            print(f"[+] Ditambah: @{r['unique_id']} room={r['room_id']} ({r['title']})")
            input("\n[Enter]...")
        elif c == "2":
            targets = load_targets()
            print("\nTARGET LIST:")
            if not targets: print("  (kosong)")
            for i, t in enumerate(targets, 1):
                print(f"  {i}. @{t['unique_id']}  room={t['room_id']}  {t.get('title','')}")
            input("\n[Enter]...")
        elif c == "3":
            targets = load_targets()
            if not targets:
                print("\n[x] target kosong. tambah dulu."); input("\n[Enter]..."); continue
            print("\nPilih reason:")
            for k, v in REASONS.items(): print(f"  {k} = {v}")
            rc = input("reason code [204/209]: ").strip() or "209"
            try: rc = int(rc)
            except ValueError: rc = 209
            rounds_s = input("Jumlah putaran per target (0 = tanpa henti): ").strip() or "1"
            rounds = int(rounds_s) if rounds_s.isdigit() else 1
            for t in targets:
                print(f"\n[*] Attack @{t['unique_id']} room={t['room_id']} reason={rc} ({REASONS.get(rc,'?')})")
                attack_target(t, rc, rounds)
            input("\n[Enter]...")
        elif c == "4":
            targets = load_targets()
            if not targets: print("\n(kosong)"); input("\n[Enter]..."); continue
            for i, t in enumerate(targets, 1): print(f"  {i}. @{t['unique_id']} room={t['room_id']}")
            idx = input("Nomor target yang dihapus: ").strip()
            if idx.isdigit() and 1 <= int(idx) <= len(targets):
                removed = targets.pop(int(idx) - 1); save_targets(targets)
                print(f"[+] Dihapus: @{removed['unique_id']}")
            input("\n[Enter]...")
        elif c == "5":
            save_targets([]); print("\n[+] targets di-reset."); input("\n[Enter]...")
        elif c == "6":
            return
        else:
            print("\n[!] pilihan salah."); input("\n[Enter]...")

if __name__ == "__main__":
    menu()
