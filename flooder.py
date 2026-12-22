# language: Python 3.11, file: flooder.py, target: Termux/Linux
import urllib.request, urllib.parse, urllib.error, json, time, random, threading, re
from signer import sign_params

LIVE_DETAIL = "https://www.tiktok.com/api/live/detail/?aid=1988&uniqueId={uid}"
REPORT_URL  = "https://www.tiktok.com/api/live/report/"

PER_ACCOUNT_GAP = (25.0, 45.0)
BURST_PER_ACCOUNT = (3, 5)
ACCOUNT_COOLDOWN = (240.0, 480.0)
WARMUP_SECONDS = (40.0, 60.0)
MAX_PARALLEL = 8
IP_RATE_LIMIT_PER_MIN = 50
REPORT_REASON = 2

GEO_HEADERS = {
    "id": {"Accept-Language": "id-ID,id;q=0.9,en;q=0.8"},
    "no": {"Accept-Language": "nb-NO,nb;q=0.9,en;q=0.8"},
    "my": {"Accept-Language": "ms-MY,ms;q=0.9,en;q=0.8"},
    "us": {"Accept-Language": "en-US,en;q=0.9"},
}

UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

def _opener(proxy: str | None):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    return urllib.request.build_opener()

def _http_post(url, data, headers, cookie="", proxy=None, timeout=8):
    encoded = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=encoded, method="POST")
    for k, v in headers.items():
        req.add_header(k, v)
    if cookie:
        req.add_header("Cookie", cookie)
    op = _opener(proxy)
    try:
        with op.open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)

def _http_get(url, headers, cookie="", proxy=None, timeout=10):
    req = urllib.request.Request(url, method="GET")
    for k, v in headers.items():
        req.add_header(k, v)
    if cookie:
        req.add_header("Cookie", cookie)
    op = _opener(proxy)
    try:
        with op.open(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)

def resolve_room(url_or_uid: str, proxy: str | None = None) -> dict | None:
    m = re.search(r"tiktok\.com/@([\w.\-]+)/live", url_or_uid)
    uid = m.group(1) if m else url_or_uid.lstrip("@").strip()
    status, body = _http_get(LIVE_DETAIL.format(uid=uid), {"User-Agent": random.choice(UA_POOL)}, proxy=proxy)
    if status != 200:
        return None
    try:
        j = json.loads(body)
    except Exception:
        return None
    room = (j.get("data") or {}).get("liveRoom") or j.get("liveRoom")
    if not room or not room.get("roomId"):
        return None
    return {"room_id": room["roomId"], "unique_id": uid, "title": room.get("title", "")}

class SenderRunner:
    def __init__(self, sender: dict):
        self.sender = sender
        self.ua = random.choice(UA_POOL)
        self.cookie = sender.get("cookie", "")
        self.geo = sender.get("geo", "id")
        self.proxy = sender.get("proxy") or None
        self.headers = {"User-Agent": self.ua, "Referer": "https://www.tiktok.com/",
                        "Accept": "application/json, text/plain, */*"}
        self.headers.update(GEO_HEADERS.get(self.geo, {}))
        self.last_sent = 0.0
        self.burst_left = random.randint(*BURST_PER_ACCOUNT)
        self.cooldown_until = 0.0
        self.warmed = False

    def warmup(self, room):
        _http_get(LIVE_DETAIL.format(uid=room["unique_id"]), self.headers, self.cookie, proxy=self.proxy)
        time.sleep(random.uniform(*WARMUP_SECONDS))
        self.warmed = True

    def ready(self) -> bool:
        if not self.warmed: return False
        now = time.time()
        if now < self.cooldown_until: return False
        if now - self.last_sent < PER_ACCOUNT_GAP[0]: return False
        return True

    def report(self, room) -> int:
        params = {
            "room_id": room["room_id"],
            "unique_id": room["unique_id"],
            "reason": REPORT_REASON,
            "reporter_id": "0",
            "enter_from": "live_detail",
        }
        signed = sign_params(params, self.ua)
        status, body = _http_post(REPORT_URL, signed, self.headers, self.cookie, proxy=self.proxy)
        if status == 429:
            return 429
        try:
            return json.loads(body).get("status_code", 0)
        except Exception:
            return -1

_buckets: dict[str, list] = {}
_bucket_lock = threading.Lock()

def ip_ok(proxy: str | None) -> bool:
    key = proxy or "direct"
    with _bucket_lock:
        now = time.time()
        if key not in _buckets:
            _buckets[key] = [IP_RATE_LIMIT_PER_MIN, now]
        b = _buckets[key]
        elapsed = now - b[1]
        b[0] = min(IP_RATE_LIMIT_PER_MIN, b[0] + elapsed * (IP_RATE_LIMIT_PER_MIN / 60.0))
        b[1] = now
        if b[0] < 1:
            return False
        b[0] -= 1
        return True

def run_flood(room: dict, senders: list[dict], on_update=None) -> dict:
    stats = {"ok": 0, "ign": 0, "429": 0, "err": 0, "sent": 0}
    lock = threading.Lock()
    stop = threading.Event()

    def worker(sender):
        runner = SenderRunner(sender)
        if not runner.warmed:
            runner.warmup(room)
        while not stop.is_set():
            if not runner.ready():
                time.sleep(1.0); continue
            if not ip_ok(runner.proxy):
                time.sleep(0.5); continue
            code = runner.report(room)
            runner.last_sent = time.time()
            runner.burst_left -= 1
            if runner.burst_left <= 0:
                runner.cooldown_until = time.time() + random.uniform(*ACCOUNT_COOLDOWN)
                runner.burst_left = random.randint(*BURST_PER_ACCOUNT)
            else:
                time.sleep(random.uniform(*PER_ACCOUNT_GAP))
            with lock:
                stats["ok"]  += code == 0
                stats["ign"] += code == 8
                stats["429"] += code == 429
                stats["err"] += code not in (0, 8, 429)
                stats["sent"] += 1
                if on_update:
                    on_update(stats)

    threads = []
    for s in senders[:MAX_PARALLEL]:
        t = threading.Thread(target=worker, args=(s,), daemon=True)
        t.start(); threads.append(t)
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(1)
    except KeyboardInterrupt:
        stop.set()
    return stats
