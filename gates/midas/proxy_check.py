"""proxy_check.py — real proxy validation (TCP → HTTP CONNECT → SOCKS5).

Used by /proxy, /addproxy, and the file-upload proxycheck branch.
Returns per-proxy dicts with latency, scheme, exit IP.
"""
import socket
import time
import concurrent.futures as cf
from urllib.parse import urlparse, quote

try:
    import curl_cffi.requests as curl_requests
except ImportError:
    curl_requests = None

TCP_TIMEOUT   = 5.0
CHECK_TIMEOUT = 8.0
CHECK_URL     = "https://api.ipify.org"


def _parse(proxy_str):
    """Returns (scheme, host, port, user, pw) or None."""
    if not proxy_str:
        return None
    s = proxy_str.strip()
    if "://" in s:
        u = urlparse(s)
        if not u.hostname or not u.port:
            return None
        return (u.scheme or "http", u.hostname, u.port,
                u.username, u.password)
    parts = s.split(":")
    if len(parts) == 4:
        ip, port, user, pw = parts
        try: port = int(port)
        except: return None
        return ("http", ip, port, user, pw)
    if len(parts) == 2:
        ip, port = parts
        try: port = int(port)
        except: return None
        return ("http", ip, port, None, None)
    return None


def _tcp_ok(host, port, timeout=TCP_TIMEOUT):
    try:
        s = socket.create_connection((host, port), timeout=timeout)
        s.close()
        return True
    except Exception:
        return False


def _try(scheme, host, port, user, pw, timeout=CHECK_TIMEOUT):
    if curl_requests is None:
        return (False, 0, "curl_cffi not installed")
    if user and pw:
        url = f"{scheme}://{quote(user, safe='')}:{quote(pw, safe='')}@{host}:{port}"
    else:
        url = f"{scheme}://{host}:{port}"
    t0 = time.time()
    try:
        r = curl_requests.get(CHECK_URL,
                              proxies={"http": url, "https": url},
                              timeout=timeout, impersonate="chrome120",
                              verify=False)
        ms = int((time.time() - t0) * 1000)
        if r.status_code == 200:
            return (True, ms, r.text.strip()[:40])
        return (False, ms, f"HTTP {r.status_code}")
    except BaseException as e:    # ← BaseException عشان يمسك أي حاجة
        ms = int((time.time() - t0) * 1000)
        msg = str(e) or type(e).__name__
        return (False, ms, msg[:80])


def _shopi_probe(proxy_str):
    try:
        from gates.shopify.shopi import test_proxy_sync
        r = test_proxy_sync(proxy_str)
        return (r.get("status") == "alive", r.get("reason", ""))
    except Exception as e:
        return (False, f"shopi probe err: {e}")


def check_one(proxy_str, try_socks5=True, shopi_fallback=False):
    out = {"proxy": proxy_str, "ok": False, "scheme": None,
           "latency_ms": 0, "ip": "", "error": "", "tcp_ok": False,
           "via": ""}

    p = _parse(proxy_str)
    if not p:
        out["error"] = "bad format"
        return out

    scheme, host, port, user, pw = p
    if not host or not port:
        out["error"] = "bad host/port"
        return out

    if not _tcp_ok(host, port):
        out["error"] = "TCP dead"
        return out
    out["tcp_ok"] = True

    schemes_to_try = [scheme]
    if scheme == "http" and try_socks5:
        schemes_to_try.append("socks5h")
    elif scheme in ("socks5", "socks5h"):
        schemes_to_try = ["socks5h"]

    for sc in schemes_to_try:
        ok, ms, info = _try(sc, host, port, user, pw)
        if ok:
            out.update(ok=True, scheme=sc, latency_ms=ms, ip=info, via=sc)
            return out
        out["error"] = info
        out["latency_ms"] = ms

    if shopi_fallback:
        ok2, msg2 = _shopi_probe(proxy_str)
        if ok2:
            out.update(ok=True, scheme="shopi", latency_ms=out["latency_ms"],
                       ip="(shopi)", via="shopi", error="")
            return out
        out["error"] = f"{out['error']} | shopi: {msg2[:40]}"

    return out


def check_many(proxy_list, workers=20, try_socks5=True, shopi_fallback=False):
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {
            ex.submit(check_one, p, try_socks5, shopi_fallback): p
            for p in proxy_list
        }
        for f in cf.as_completed(futures):
            try:
                yield f.result()
            except Exception as e:
                yield {"proxy": futures[f], "ok": False, "scheme": None,
                       "latency_ms": 0, "ip": "", "error": str(e)[:80],
                       "tcp_ok": False, "via": ""}