# language: Python 3.11, file: probe.py, target: Termux/Linux
import json, re, sys, urllib.parse, urllib.request, urllib.error

LIVE_PAGE = "https://www.tiktok.com/@{uid}/live"
WEBCAST_REPORT = "https://webcast.tiktok.com/webcast/room/report/"
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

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

def resolve_room_id(uid):
    st, page = http(LIVE_PAGE.format(uid=uid), headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"})
    if st == 200:
        m = re.search(r'"roomId"\s*:\s*"?(\d{15,22})"?', page) or re.search(r'room_id=(\d{15,22})', page)
        if m: return m.group(1)
    st, body = http(f"https://webcast.tiktok.com/webcast/room/info_by_user/?unique_id={uid}&aid=1988",
                    headers={"User-Agent": UA, "Referer": "https://www.tiktok.com/"})
    if st == 200:
        m = re.search(r'"roomId"\s*:\s*"?(\d{15,22})"?', body)
        if m: return m.group(1)
    return None

def show(tag, st, body):
    print(f"[{tag}] HTTP {st} -> {body[:280]!r}")

def main():
    uid = sys.argv[1] if len(sys.argv) > 1 else input("username (@xxx): ").strip().lstrip("@")
    rid = resolve_room_id(uid)
    print("room_id:", rid)
    if not rid: return

    base = {"room_id": rid, "room": rid, "reason": "209", "reporter_user_id": "0",
            "device_id": "056007", "aid": "1988", "app_name": "webcast"}
    qs = urllib.parse.urlencode(base)
    hc = {"User-Agent": UA, "Referer": "https://www.tiktok.com/", "Origin": "https://www.tiktok.com",
          "Accept": "application/json, text/plain, */*"}
    ct = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}

    st, b = http(WEBCAST_REPORT, "POST", qs.encode(), {**hc, **ct}); show("A post-form-nosign", st, b)
    st, b = http(WEBCAST_REPORT + "?" + qs, "GET", None, hc);         show("B get-query-nosign", st, b)
    st, b = http(WEBCAST_REPORT + "?" + qs, "POST", b"", hc);         show("C post-query-nosign", st, b)

    minimal = {"room": rid, "reason": "209", "reporter_user_id": "0", "device_id": "056007", "aid": "1988"}
    qsm = urllib.parse.urlencode(minimal)
    st, b = http(WEBCAST_REPORT, "POST", qsm.encode(), {**hc, **ct}); show("D post-form-minimal", st, b)

    try:
        from tiktok_sign import sign as tt_sign, pick_ms_token
        sq, sh = tt_sign(list(base.items()), UA, ms_token=pick_ms_token())
        he = {**hc}; he.update({str(k): str(v) for k, v in (sh or {}).items()})
        st, b = http(WEBCAST_REPORT + "?" + sq, "POST", b"", he); show("E xgnarly-query", st, b)
        st, b = http(WEBCAST_REPORT + "?" + sq, "POST", qs.encode(), {**he, **ct}); show("F xgnarly-query+body", st, b)
    except Exception as e:
        print("[E/F] sign err:", e)

if __name__ == "__main__":
    main()
