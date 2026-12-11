"""test_strawhouse.py — diagnose why Braintree Auth fails."""
import pickle, sys, os

import requests
import urllib3
urllib3.disable_warnings()

UA = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36")
SITE = "https://strawhousecoffee.com"
PKL = "data/fe2.pkl" if os.path.exists("data/fe2.pkl") else "fe2.pkl"

print(f"pkl: {PKL}  exists={os.path.exists(PKL)}")
if not os.path.exists(PKL):
    sys.exit("fe2.pkl not found")

with open(PKL, "rb") as f:
    raw = pickle.load(f)

accounts = raw.get("accounts") if isinstance(raw, dict) else None
if accounts:
    acc = accounts[0]
    print(f"format: accounts list (n={len(accounts)})")
    email = acc.get("email")
    cookies = acc.get("cookies") or {}
else:
    print(f"format: legacy dict (n={len(raw)})")
    email, cookies = next(iter(raw.items()))
    if not isinstance(cookies, dict):
        sys.exit("malformed pkl")

print(f"account: {email}")
print(f"cookies: {len(cookies)}")

for proxy_str in (None,):
    s = requests.Session()
    s.headers["User-Agent"] = UA
    s.verify = False
    for k, v in cookies.items():
        s.cookies.set(k, v, domain=".strawhousecoffee.com")

    print(f"\n--- proxy={proxy_str or 'Direct'} ---")
    try:
        r = s.get(f"{SITE}/my-account/add-payment-method/", timeout=20)
    except Exception as e:
        print(f"  request ERROR: {type(e).__name__}: {str(e)[:100]}")
        continue

    print(f"  HTTP: {r.status_code}")
    print(f"  final URL: {r.url}")
    print(f"  login redirect? {'login' in r.url.lower()}")
    body = r.text or ""
    print(f"  has 'client_token_nonce':    {'client_token_nonce' in body}")
    print(f"  has 'add-payment-method':    {'add-payment-method' in body}")
    print(f"  has 'woocommerce':           {'woocommerce' in body.lower()}")
    print(f"  body size: {len(body)}")
    print(f"  body[0:300]: {body[:300]}")