
"""gate.py — detect payment gateway + antibot protection in HTML."""
from __future__ import annotations


import os as _os
_os.chdir(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_os.path.join(_ROOT, "data") if _os.path.isdir(_os.path.join(_ROOT, "data")) else _ROOT)
import re
import urllib3
from concurrent.futures import ThreadPoolExecutor

import requests

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
TIMEOUT = 12
MAX_WORKERS = 20

GATEWAY_KEYWORDS = {
    'stripe':       ['stripe.com', 'js.stripe.com', 'pk_live_', 'pk_test_'],
    'braintree':    ['braintreegateway.com', 'braintree-api.com', 'clientToken'],
    'paypal':       ['paypal.com', 'paypalobjects.com', 'paypal-commerce'],
    'adyen':        ['adyen.com', 'checkoutshopper'],
    'authorize.net':['authorize.net', 'accept.js', 'AcceptCore'],
    'square':       ['squareup.com', 'square.com', 'sqpaymentform'],
    'razorpay':     ['razorpay.com', 'checkout.razorpay'],
    'shopify':      ['cdn.shopify.com', 'myshopify.com', 'Shopify.theme'],
    'woocommerce':  ['woocommerce', 'wc-ajax', 'wc_stripe', 'wc-braintree'],
    'magento':      ['magento', 'mage/'],
    'bigcommerce':  ['bigcommerce.com'],
    'worldpay':     ['worldpay.com'],
    'checkout.com': ['checkout.com', 'checkout-web'],
    '2checkout':    ['2checkout.com'],
    'recurly':      ['recurly.com'],
    'clover': ['clover.com', 'clover.js', 'clover_pk', 'clover-public-key'],
}

ANTIBOT_KEYWORDS = {
    'cloudflare':  ['__cfduid', 'cf-chl-', 'cf_chl_opt', 'cdn-cgi/challenge-platform'],
    'recaptcha':   ['recaptcha/api.js', 'g-recaptcha', 'recaptcha/enterprise.js'],
    'hcaptcha':    ['hcaptcha.com/1/api.js', 'h-captcha'],
    'turnstile':   ['challenges.cloudflare.com/turnstile', 'cf-turnstile'],
    'datadome':    ['datadome', 'dd_cookie'],
    'perimeterx':  ['px-captcha', 'perimeterx', '_pxAppId'],
}


def _fetch(url: str, session: requests.Session) -> str:
    try:
        r = session.get(url, timeout=TIMEOUT, verify=False, allow_redirects=True)
        return r.text or ""
    except Exception:
        return ""


def _detect(html: str) -> dict:
    low = html.lower()
    gateways = [k for k, kws in GATEWAY_KEYWORDS.items() if any(kw.lower() in low for kw in kws)]
    antibots = [k for k, kws in ANTIBOT_KEYWORDS.items() if any(kw.lower() in low for kw in kws)]
    return {"gateways": gateways, "antibot": antibots}


def check_url(url: str) -> dict:
    """Fetch one URL, detect gateways + antibot. Returns dict."""
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Accept": "text/html,*/*"})
    html = _fetch(url, session)
    if not html:
        return {"url": url, "status": "dead", "gateways": [], "antibot": []}
    detected = _detect(html)
    if not detected["gateways"]:
        status = "no_gateway"
    elif detected["antibot"]:
        status = "captcha"
    else:
        status = "alive"
    return {"url": url, "status": status, **detected}


def scan_urls(urls: list, require_no_antibot: bool = True) -> list:
    """
    Return list of URLs that have a payment gateway AND no antibot.
    Used by /dork and /gate in the bot.
    """
    if not urls:
        return []
    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for r in ex.map(check_url, urls):
            if not r.get("gateways"):
                continue
            if require_no_antibot and r.get("antibot"):
                continue
            results.append(r["url"])
    return results


def scan_urls_detailed(urls: list) -> list:
    """Same as scan_urls but returns full dicts (with gateways/antibot info)."""
    if not urls:
        return []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        return list(ex.map(check_url, urls))