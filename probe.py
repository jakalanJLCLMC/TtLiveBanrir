# language: Python 3.11, file: probe.py, target: Termux/Linux
import json, re, sys, random, string, urllib.parse, urllib.request, urllib.error

LIVE_PAGE = "https://www.tiktok.com/@{uid}/live"
API_LIVE_USER = "https://www.tiktok.com/api-live/user/room/?aid=1988&sourceType=54&uniqueId={uid}"
WEBCAST_INFO = "https://webcast.tiktok.com/webcast/room/info_by_user/?unique_id={uid}&aid=1988"
WEBCAST_REPORT = "https://webcast.tiktok.com/webcast/room/report/"
WEB_REPORT = "https://www.tiktok.com/api/live/report/"

UA_WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def http(url, method="GET", body=None, headers=None, timeout=12):
    headers = headers or {}
    req = urllib.request.Request(url, data=body, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, f"CONN_ERR: {e}"

def _rid_from(text):
    if not text: return None
    for p in (r'"roomId"\s*:\s*"?(\d{15,22})"?', r'\\"roomId\\"\s*:\s*\\"(\d{15,22})\\"',
              r'"room_id"\s*:\s*"?(\d{15,22})"?', r'"id_str"\s*:\s*"(\d{15,22})"'):
        m = re.search(p, text)
        if m: return m.group(1)
    return None

def resolve_room_id(uid):
    for url in (API_LIVE_USER.format(uid=uid), WEBCAST_INFO.format(uid=uid)):
        st, body = http(url, headers={"User-Agent": UA_WIN, "Referer": "https://www.tiktok.com/"})
        if st == 200:
            r = _rid_from(body)
            if r: return r
    st, page = http(LIVE_PAGE.format(uid=uid), headers={"User-Agent": UA_WIN, "Referer": "https://www.tiktok.com/"})
    return _rid_from(page) if st == 200 else None

def show(tag, st, body):
    print(f"[{tag}] HTTP {st} -> {body[:260]!r}")

def gen_ms():
    return "".join(random.choice(string.ascii_letters + string.digits + "-_") for _ in range(107))

def xb_sign(params, ua):
    import xbogus as xb
    qs = urllib.parse.urlencode(params)
    for fn in ("sign", "x_bogus", "xbogus", "gen_xbogus", "get_x_bogus"):
        if hasattr(xb, fn):
            f = getattr(xb, fn)
            try:
                res = f(qs, ua)
            except TypeError:
                try:
                    res = f(params, ua)
                except TypeError:
                    res = f(ua, qs)
            if isinstance(res, tuple):
                return res[0], (res[1] if len(res) > 1 else {})
            if isinstance(res, str):
                if "X-Bogus=" in res:
                    return res, {}
                return qs + "&X-Bogus=" + res, {}
    raise RuntimeError("xbogus fn not found: " + str(dir(xb)))

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else input("room_id / @username: ").strip()
    rid = arg if (arg.isdigit() and 15 <= len(arg) <= 22) else resolve_room_id(arg.lstrip("@"))
    print("room_id:", rid)
    if not rid: return

    base = {"room_id": rid, "room": rid, "reason": "209", "reporter_user_id": "0",
            "device_id": "056007", "aid": "1988", "app_name": "webcast"}
    qs = urllib.parse.urlencode(base)
    hc = {"User-Agent": UA_WIN, "Referer": "https://www.tiktok.com/", "Origin": "https://www.tiktok.com",
          "Accept": "application/json, text/plain, */*"}
    ct = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
    ms = gen_ms()

    # xbogus klasik
    try:
        b_base = {**base, "msToken": ms}
        sqx, shx = xb_sign(b_base, UA_WIN)
        hex_ = {**hc}; hex_.update({str(k): str(v) for k, v in (shx or {}).items()})
        st, b = http(WEBCAST_REPORT + "?" + sqx, "POST", b"", hex_);                 show("H webcast-xbogus-query", st, b)
        st, b = http(WEBCAST_REPORT + "?" + sqx, "POST", qs.encode(), {**hex_, **ct}); show("I webcast-xbogus-body", st, b)
        st, b = http(WEB_REPORT + "?" + sqx, "POST", qs.encode(), {**hex_, **ct});     show("J www-report-xbogus", st, b)
    except Exception as e:
        print("[H/I/J] xbogus err:", repr(e))

    # tiktok_sign + UA windows
    try:
        from tiktok_sign import sign as tt_sign
        sq, sh = tt_sign(list(base.items()), UA_WIN, ms_token=ms)
        he = {**hc}; he.update({str(k): str(v) for k, v in (sh or {}).items()})
        st, b = http(WEBCAST_REPORT + "?" + sq, "POST", qs.encode(), {**he, **ct}); show("K webcast-xgnarly-win", st, b)
        st, b = http(WEB_REPORT + "?" + sq, "POST", qs.encode(), {**he, **ct});      show("L www-report-xgnarly-win", st, b)
    except Exception as e:
        print("[K/L] tiktok_sign err:", repr(e))

if __name__ == "__main__":
    main()
