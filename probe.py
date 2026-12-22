# language: Python 3.11, file: probe.py, target: Termux/Linux
import re, sys, random, string, urllib.parse, urllib.request, urllib.error
from tiktok_sign import sign as tt_sign

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
WEB_REPORT = "https://www.tiktok.com/api/live/report/"
API_LIVE_USER = "https://www.tiktok.com/api-live/user/room/?aid=1988&sourceType=54&uniqueId={uid}"

def http(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in (headers or {}).items(): req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=12) as r: return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e: return e.code, e.read().decode("utf-8", "replace")
    except Exception as e: return -1, f"ERR {e}"

def rid_of(uid):
    st, b = http(API_LIVE_USER.format(uid=uid), headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"})
    m = re.search(r'"roomId"\s*:\s*"?(\d{15,22})"?', b) if st == 200 else None
    return m.group(1) if m else None

def ms107():
    return "".join(random.choice(string.ascii_letters + string.digits + "-_") for _ in range(107))

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else input("room_id / @user: ").strip()
    rid = arg if arg.isdigit() and 15 <= len(arg) <= 22 else rid_of(arg.lstrip("@"))
    print("room_id:", rid)
    if not rid: return

    base = [("room_id", rid), ("reason", "209"), ("reporter_user_id", "0"),
            ("device_id", "056007"), ("aid", "1988"), ("app_name", "webcast")]
    qs = urllib.parse.urlencode(base)
    hc = {"User-Agent": UA, "Referer": f"https://www.tiktok.com/", "Origin": "https://www.tiktok.com",
          "Accept": "application/json, text/plain, */*",
          "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}

    # 1) POST body kosong, query ditandatangani dgn body=b""
    sq, sh = tt_sign(base, UA, ms_token=ms107())
    he = {**hc, **(sh or {})}
    st, b = http(WEB_REPORT + "?" + sq, "POST", b"", he)
    print("[G1 POST-empty-body]", st, b[:240])

    # 2) POST body=qs, ditandatangani dgn body=qs
    sq2, sh2 = tt_sign(base, UA, ms_token=ms107(), body=qs.encode())
    he2 = {**hc, **(sh2 or {})}
    st, b = http(WEB_REPORT + "?" + sq2, "POST", qs.encode(), he2)
    print("[G2 POST-body-qs]", st, b[:240])

    # 3) GET query saja
    sq3, sh3 = tt_sign(base, UA, ms_token=ms107())
    he3 = {**hc, **(sh3 or {})}
    st, b = http(WEB_REPORT + "?" + sq3, "GET", None, he3)
    print("[G3 GET-query]", st, b[:240])

if __name__ == "__main__":
    main()
