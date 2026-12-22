# language: Python 3.11, file: filter_proxy.py, target: Termux/Linux
import urllib.request, concurrent.futures

RAW = "proxies_raw.txt"
OUT = "proxies.txt"
TEST_URL = "https://api.ipify.org/?format=text"
TIMEOUT = 5
WORKERS = 80

def norm(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    return line if "://" in line else "http://" + line

def check(proxy):
    try:
        op = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
        req = urllib.request.Request(TEST_URL, headers={"User-Agent": "Mozilla/5.0"})
        with op.open(req, timeout=TIMEOUT) as r:
            body = r.read(60).decode("utf-8", "replace").strip()
            if r.status == 200 and body:
                return proxy, body
    except Exception:
        pass
    return None

def main():
    lines = [norm(x) for x in open(RAW).read().splitlines()]
    proxies = list(dict.fromkeys([x for x in lines if x]))
    print(f"[*] testing {len(proxies)} proxies (workers={WORKERS})...")
    alive = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        for i, res in enumerate(ex.map(check, proxies), 1):
            if res:
                alive.append(res[0])
                print(f"[OK] {res[0]} -> {res[1]}")
            if i % 200 == 0:
                print(f"[*] {i}/{len(proxies)} alive={len(alive)}")
    with open(OUT, "w") as f:
        for p in alive:
            f.write(p + "\n")
    print(f"\n[+] alive: {len(alive)}/{len(proxies)} -> {OUT}")

if __name__ == "__main__":
    main()
