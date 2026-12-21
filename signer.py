# language: Python 3.11, file: signer.py, target: Termux/Linux
import time, random, hashlib, urllib.parse, string

def gen_mstoken(length: int = 107) -> str:
    alphabet = string.ascii_letters + string.digits + "-_"
    return "".join(random.choice(alphabet) for _ in range(length))

_XB_ALPHABET = "Dkdpgh4ZKsQB80/Mfvw36XI1R25-WUAlEi7NLboqYTOPuzmFjJnryx9HVGcaStCe"

def _mix(a: int, b: int, c: int, d: int) -> int:
    a = (a ^ b) & 0xFFFFFFFF
    a = (a + c) & 0xFFFFFFFF
    a = (a ^ d) & 0xFFFFFFFF
    return a & 0xFF

def _encode_xb(buf: bytes) -> str:
    out = []
    for i in range(0, len(buf), 3):
        chunk = buf[i:i+3]
        n = 0
        for j, byte in enumerate(chunk):
            n |= byte << (8 * (2 - j))
        out.append(_XB_ALPHABET[(n >> 18) & 0x3F])
        out.append(_XB_ALPHABET[(n >> 12) & 0x3F])
        out.append(_XB_ALPHABET[(n >> 6) & 0x3F])
        out.append(_XB_ALPHABET[n & 0x3F])
    return "".join(out)[:28]

def gen_xbogus(params: dict, user_agent: str, ts: int | None = None) -> str:
    ts = ts or int(time.time())
    qs = "&".join(f"{k}={urllib.parse.quote(str(params[k]), safe='')}"
                  for k in sorted(params.keys()))
    p_hash = hashlib.md5(qs.encode()).digest()[:4]
    ua_hash = hashlib.md5(user_agent.encode()).digest()[:4]
    t_hash = ts.to_bytes(4, "big")
    buf = bytearray()
    buf += t_hash
    buf += p_hash
    buf += ua_hash
    for i in range(16):
        buf.append(_mix(p_hash[i % 4], ua_hash[i % 4], t_hash[i % 4], i))
    return _encode_xb(bytes(buf))

def sign_params(params: dict, user_agent: str,
                mstoken: str | None = None, ts: int | None = None) -> dict:
    p = dict(params)
    p["msToken"] = mstoken or gen_mstoken()
    p["X-Bogus"] = gen_xbogus(p, user_agent, ts)
    return p

if __name__ == "__main__":
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    sample = {"room_id": "7400000000000000000", "unique_id": "test", "reason": 2,
              "reporter_id": "0", "enter_from": "live_detail"}
    signed = sign_params(sample, ua, ts=1700000000)
    print("msToken len:", len(signed["msToken"]))
    print("X-Bogus   :", signed["X-Bogus"], "len:", len(signed["X-Bogus"]))
    assert len(signed["msToken"]) == 107
    assert len(signed["X-Bogus"]) == 28
    assert all(c in _XB_ALPHABET for c in signed["X-Bogus"])
    print("shape OK")
