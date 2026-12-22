# language: Python 3.11, file: tiktok_login.py, target: Termux/Linux
import urllib.request, urllib.parse, urllib.error, json, http.cookiejar
from signer import sign_params

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def _opener(jar, proxy=None):
    handlers = [urllib.request.HTTPCookieProcessor(jar)]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener(*handlers)

def _post(op, url, data):
    encoded = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=encoded, method="POST")
    req.add_header("User-Agent", UA)
    req.add_header("Referer", "https://www.tiktok.com/")
    req.add_header("Accept", "application/json, text/plain, */*")
    try:
        with op.open(req, timeout=15) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)

def _cookie_header(jar):
    return "; ".join(f"{c.name}={c.value}" for c in jar)

def _has_session(jar):
    return any(c.name in ("sessionid", "sessionid_ss", "sid_tt") and c.value for c in jar)

def login_password(identifier: str, password: str, proxy: str | None = None):
    jar = http.cookiejar.CookieJar()
    op = _opener(jar, proxy)
    try: op.open("https://www.tiktok.com/", timeout=10)
    except Exception: pass
    data = sign_params({"username": identifier, "password": password,
                        "service": "https://www.tiktok.com/", "aid": "1988"}, UA)
    st, body = _post(op, "https://www.tiktok.com/passport/web/login/", data)
    if _has_session(jar):
        return True, _cookie_header(jar)
    try: j = json.loads(body)
    except Exception: return False, f"http={st} body={body[:120]}"
    msg = j.get("message") or (j.get("data") or {}).get("description") or "login gagal / butuh captcha"
    return False, msg
