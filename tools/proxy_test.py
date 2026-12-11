
"""proxy_test2.py — deep proxy diagnostic (multiple proxies, multiple methods)."""

import os as _os
_os.chdir(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_os.path.join(_ROOT, "data") if _os.path.isdir(_os.path.join(_ROOT, "data")) else _ROOT)
import time
import json
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# كل البروكسيات اللي عندك
PROXIES = [
    "31.59.20.176:6754:kzryjdma:k9kbt0veo7dv",
    "45.38.107.97:6014:kzryjdma:k9kbt0veo7dv",
    "64.137.96.74:6641:kzryjdma:k9kbt0veo7dv",
    "198.23.243.226:6361:kzryjdma:k9kbt0veo7dv",
    "38.154.185.97:6370:kzryjdma:k9kbt0veo7dv",
    "84.247.60.125:6095:kzryjdma:k9kbt0veo7dv",
    "142.111.67.146:5611:kzryjdma:k9kbt0veo7dv",
    "191.96.254.138:6185:kzryjdma:k9kbt0veo7dv",
    "31.58.9.4:6077:kzryjdma:k9kbt0veo7dv",
    "198.46.161.42:5092:kzryjdma:k9kbt0veo7dv",
]


def test_with_requests(proxy, timeout=10):
    """Test with requests library."""
    import requests
    p = proxy.split(":")
    url = f"http://{p[2]}:{p[3]}@{p[0]}:{p[1]}"
    try:
        t0 = time.time()
        r = requests.get(
            "https://api.ipify.org?format=json",
            proxies={"http": url, "https": url},
            timeout=timeout,
            verify=False,
        )
        dt = time.time() - t0
        if r.status_code == 200:
            return f"✅ {dt:.1f}s → {r.json().get('ip','?')}"
        return f"⚠️ HTTP {r.status_code} ({dt:.1f}s)"
    except requests.Timeout:
        return "❌ requests: TIMEOUT"
    except requests.ProxyError as e:
        return f"❌ requests: PROXY_ERR {str(e)[:60]}"
    except Exception as e:
        return f"❌ requests: {type(e).__name__} {str(e)[:60]}"


def test_with_curl_cffi(proxy, timeout=10):
    """Test with curl_cffi (better TLS fingerprint, uses libcurl)."""
    try:
        from curl_cffi import requests as cffi_requests
    except ImportError:
        return "⚠️ curl_cffi not installed"

    p = proxy.split(":")
    url = f"http://{p[2]}:{p[3]}@{p[0]}:{p[1]}"
    try:
        t0 = time.time()
        r = cffi_requests.get(
            "https://api.ipify.org?format=json",
            proxies={"http": url, "https": url},
            timeout=timeout,
            impersonate="chrome120",
            verify=False,
        )
        dt = time.time() - t0
        if r.status_code == 200:
            return f"✅ {dt:.1f}s → {r.json().get('ip','?')}"
        return f"⚠️ HTTP {r.status_code} ({dt:.1f}s)"
    except Exception as e:
        return f"❌ curl_cffi: {type(e).__name__} {str(e)[:60]}"


def test_http_only(proxy, timeout=10):
    """Test using plain HTTP (no TLS) to rule out TLS issues."""
    import requests
    p = proxy.split(":")
    url = f"http://{p[2]}:{p[3]}@{p[0]}:{p[1]}"
    try:
        t0 = time.time()
        r = requests.get(
            "http://httpbin.org/ip",
            proxies={"http": url, "https": url},
            timeout=timeout,
        )
        dt = time.time() - t0
        if r.status_code == 200:
            data = r.json()
            return f"✅ HTTP-only {dt:.1f}s → {data.get('origin','?')}"
        return f"⚠️ HTTP-only HTTP {r.status_code} ({dt:.1f}s)"
    except requests.Timeout:
        return "❌ HTTP-only: TIMEOUT"
    except Exception as e:
        return f"❌ HTTP-only: {type(e).__name__} {str(e)[:60]}"


if __name__ == "__main__":
    print("=" * 90)
    print("Testing all proxies with 3 methods")
    print("=" * 90)

    for i, px in enumerate(PROXIES, 1):
        print(f"\n[{i}/10] {px.split(':')[0]}:{px.split(':')[1]}")

        r1 = test_with_requests(px, timeout=10)
        print(f"   requests    → {r1}")

        r2 = test_with_curl_cffi(px, timeout=10)
        print(f"   curl_cffi   → {r2}")

        r3 = test_http_only(px, timeout=10)
        print(f"   http-only   → {r3}")

    print("\n" + "=" * 90)
    print("DONE")
    print("=" * 90)