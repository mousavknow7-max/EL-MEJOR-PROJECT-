
"""
dork.py — multi-engine URL scraper with Google Custom Search for complex queries.

Engines:
  - Google CSE    → for queries with operators ("...", OR, -, site:, inurl:)
  - DuckDuckGo    → fallback for simple queries
  - Bing          → fallback for simple queries
  - Brave         → last resort (rate-limited usually)

One URL per root domain, big platforms filtered out.
"""
from __future__ import annotations


import os as _os
_os.chdir(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_os.path.join(_ROOT, "data") if _os.path.isdir(_os.path.join(_ROOT, "data")) else _ROOT)
import asyncio
import html as _html_mod
import json
import logging
import os
import re
from urllib.parse import quote_plus, urlparse, unquote, parse_qs

from curl_cffi.requests import AsyncSession

log = logging.getLogger("dork")
log.setLevel(logging.DEBUG)

MAX_PAGES = 10
PAGE_DELAY = 1.0
REQ_TIMEOUT = 30

# ── Load Google config if present ─────────────────────────────────────────────
_CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dork_config.json")
_GOOGLE_API_KEY = ""
_GOOGLE_CX = ""
_USE_GOOGLE_FOR_COMPLEX = True

try:
    if os.path.exists(_CONFIG_FILE):
        with open(_CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        _GOOGLE_API_KEY = (cfg.get("google_api_key") or "").strip()
        _GOOGLE_CX = (cfg.get("google_cx") or "").strip()
        _USE_GOOGLE_FOR_COMPLEX = bool(cfg.get("use_google_for_complex", True))
        if _GOOGLE_API_KEY and _GOOGLE_CX:
            log.info("[dork] Google CSE config loaded")
except Exception as e:
    log.warning(f"[dork] failed to load config: {e}")


_HEADERS = {
    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "accept-encoding": "gzip, deflate",
    "accept-language": "en-US,en;q=0.9",
    "sec-fetch-dest": "document",
    "sec-fetch-mode": "navigate",
    "sec-fetch-site": "none",
    "upgrade-insecure-requests": "1",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
}


_BLOCKED_DOMAINS = {
    "facebook.com", "fb.com", "twitter.com", "x.com", "instagram.com",
    "linkedin.com", "pinterest.com", "tiktok.com", "reddit.com", "snapchat.com",
    "telegram.org", "t.me", "whatsapp.com", "discord.com", "tumblr.com",
    "quora.com", "vk.com", "weibo.com",
    "youtube.com", "youtu.be", "vimeo.com", "dailymotion.com", "twitch.tv",
    "rumble.com", "bitchute.com",
    "play.google.com", "apps.apple.com", "apple.com", "microsoft.com",
    "amazon.com", "amazon.co.uk", "amazon.in", "amazon.de", "amazon.fr",
    "ebay.com", "ebay.co.uk", "aliexpress.com", "etsy.com", "walmart.com",
    "wish.com", "shopify.com", "alibaba.com",
    "github.com", "stackoverflow.com", "medium.com", "dev.to", "npmjs.com",
    "pypi.org", "gitlab.com", "bitbucket.org", "codepen.io", "jsfiddle.net",
    "hackerone.com", "bugcrowd.com",
    "trustpilot.com", "yelp.com", "tripadvisor.com", "glassdoor.com",
    "sitejabber.com", "g2.com", "capterra.com", "producthunt.com",
    "google.com", "bing.com", "yahoo.com", "duckduckgo.com", "baidu.com",
    "yandex.com", "aol.com", "ask.com", "brave.com", "search.brave.com",
    "wikipedia.org", "wikimedia.org", "wikidata.org", "wiktionary.org",
    "bbc.com", "bbc.co.uk", "cnn.com", "nytimes.com", "reuters.com",
    "techcrunch.com", "theguardian.com", "forbes.com", "bloomberg.com",
    "businessinsider.com", "wired.com", "washingtonpost.com",
    "huffpost.com", "independent.co.uk", "telegraph.co.uk",
    "cloudflare.com", "wordpress.com", "blogger.com", "wix.com",
    "squarespace.com", "weebly.com", "godaddy.com",
    "support.google.com", "accounts.google.com", "mail.google.com",
    "drive.google.com", "maps.google.com", "docs.google.com",
    "adobe.com", "salesforce.com", "oracle.com", "ibm.com", "cisco.com",
    "intel.com", "hp.com", "dell.com", "samsung.com", "lg.com",
}

_SHORT_SLD = {"co", "com", "org", "net", "gov", "edu", "ac", "me", "ne", "or"}


def _root_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        parts = host.split(".")
        if len(parts) >= 3 and parts[-2] in _SHORT_SLD:
            return ".".join(parts[-3:])
        if len(parts) >= 2:
            return ".".join(parts[-2:])
        return host
    except Exception:
        return url


def _is_blocked(root: str) -> bool:
    if not root:
        return True
    if root.endswith(".brave.com") or root == "brave.com":
        return True
    return any(root == bd or root.endswith("." + bd) for bd in _BLOCKED_DOMAINS)


def _proxy_str_to_curl(proxy):
    if not proxy:
        return None
    proxy = proxy.strip()
    if proxy.startswith(("http://", "https://", "socks5://", "socks4://")):
        return {"http": proxy, "https": proxy}
    parts = proxy.split(":")
    if len(parts) == 4:
        ip, port, user, pw = parts
        url = f"http://{user}:{pw}@{ip}:{port}"
    elif len(parts) == 2:
        url = f"http://{parts[0]}:{parts[1]}"
    else:
        return None
    return {"http": url, "https": url}


# ── Query complexity detection ───────────────────────────────────────────────

_COMPLEX_OPERATORS = ('"', " OR ", " AND ", " -", "-word", "site:", "inurl:",
                     "intitle:", "filetype:", "(", ")")


def _is_complex_query(query: str) -> bool:
    """Heuristic: does this query need a real search engine (Google/Brave)?"""
    q = query or ""
    if any(op in q for op in _COMPLEX_OPERATORS):
        return True
    if q.count('"') >= 2:
        return True
    return False


# ── Google Custom Search API ─────────────────────────────────────────────────

async def _google_cse_search(session, query: str, max_results: int = 100) -> list:
    """Google Custom Search JSON API — free tier 100 queries/day."""
    if not (_GOOGLE_API_KEY and _GOOGLE_CX):
        log.warning("[dork] google CSE not configured")
        return []

    urls = []
    for start in range(1, min(max_results, 100), 10):
        params = {
            "key": _GOOGLE_API_KEY,
            "cx": _GOOGLE_CX,
            "q": query,
            "num": 10,
            "start": start,
            "safe": "off",
        }
        try:
            r = await session.get(
                "https://www.googleapis.com/customsearch/v1",
                params=params,
                timeout=20,
            )
            if r.status_code == 429:
                log.warning("[dork] google CSE: 429 quota exceeded")
                break
            if r.status_code != 200:
                log.warning(f"[dork] google CSE status={r.status_code} body={r.text[:200]}")
                break
            data = r.json()
        except Exception as e:
            log.warning(f"[dork] google CSE err: {e}")
            break

        items = data.get("items") or []
        for it in items:
            link = it.get("link")
            if link:
                urls.append(link)
        if len(items) < 10:
            break
        await asyncio.sleep(0.3)

    log.info(f"[dork] google CSE returned {len(urls)} URLs")
    return urls


# ── HTML extraction helpers ──────────────────────────────────────────────────

def _extract_external(html: str, exclude_hosts: tuple) -> list:
    seen = set()
    urls = []
    for m in re.finditer(r'href=["\']?(https?://[^"\'>\s]+)', html):
        h = _html_mod.unescape(m.group(1))
        host = urlparse(h).netloc.lower()
        if any(ex in host for ex in exclude_hosts):
            continue
        if h not in seen:
            seen.add(h)
            urls.append(h)
    return urls


def _extract_ddg_lite(html: str) -> list:
    urls = []
    seen = set()
    for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*class="result-link"', html):
        h = _html_mod.unescape(m.group(1))
        if h not in seen:
            seen.add(h)
            urls.append(h)
    if urls:
        return urls
    return _extract_external(html, ("duckduckgo.com",))


def _extract_ddg_html(html: str) -> list:
    urls = []
    seen = set()
    for m in re.finditer(r'href="(//duckduckgo\.com/l/\?uddg=[^"]+)"', html):
        raw = m.group(1)
        try:
            qs = parse_qs(urlparse("https:" + raw).query)
            if "uddg" in qs:
                real = unquote(qs["uddg"][0])
                if real not in seen:
                    seen.add(real)
                    urls.append(real)
        except Exception:
            continue
    if urls:
        return urls
    return _extract_external(html, ("duckduckgo.com",))


def _extract_bing(html: str) -> list:
    return _extract_external(html, ("bing.com", "microsoft.com", "msn.com"))


def _extract_brave(html: str) -> list:
    return _extract_external(html, ("brave.com", "search.brave.com"))


_EXTRACTORS = {
    "ddg-lite": _extract_ddg_lite,
    "ddg-html": _extract_ddg_html,
    "bing":     _extract_bing,
    "brave":    _extract_brave,
}


def _page_url(engine: str, q_enc: str, page: int) -> str:
    if engine == "ddg-lite":
        base = f"https://lite.duckduckgo.com/lite/?q={q_enc}"
        return base + (f"&s={page * 20}" if page else "")
    if engine == "ddg-html":
        base = f"https://html.duckduckgo.com/html/?q={q_enc}"
        return base + (f"&s={page * 30}" if page else "")
    if engine == "bing":
        base = f"https://www.bing.com/search?q={q_enc}"
        return base + (f"&first={page * 10 + 1}" if page else "")
    if engine == "brave":
        base = f"https://search.brave.com/search?q={q_enc}&source=desktop"
        return base + (f"&offset={page}" if page else "")
    return ""


async def _run_engine(session, engine, query, max_pages, proxies):
    q_enc = quote_plus(query)
    all_urls = []
    extractor = _EXTRACTORS[engine]

    for page in range(max_pages):
        url = _page_url(engine, q_enc, page)
        if not url:
            break
        kwargs = {"headers": _HEADERS, "timeout": REQ_TIMEOUT}
        if proxies:
            kwargs["proxies"] = proxies

        try:
            resp = await session.get(url, **kwargs)
            log.info(f"[dork] {engine} p{page+1} status={resp.status_code} len={len(resp.text)}")
            if resp.status_code != 200:
                break
            html = resp.text
        except Exception as exc:
            log.warning(f"[dork] {engine} p{page+1} err: {type(exc).__name__}: {exc}")
            break

        page_urls = extractor(html)
        log.info(f"[dork] {engine} p{page+1} raw={len(page_urls)}")
        all_urls.extend(page_urls)

        if not page_urls and page > 0:
            break
        await asyncio.sleep(PAGE_DELAY)

    return all_urls


# ── Main entry point ─────────────────────────────────────────────────────────

async def scrape_dork(
    query: str,
    proxy: str | None = None,
    max_pages: int = MAX_PAGES,
    on_progress=None,
) -> list:
    """Scrape search engines. Uses Google CSE for complex queries."""
    proxies = _proxy_str_to_curl(proxy)
    seen_domains = set()
    clean_urls = []
    raw_urls = []

    is_complex = _is_complex_query(query)
    google_ready = bool(_GOOGLE_API_KEY and _GOOGLE_CX)

    log.info(
        f"[dork] query={query!r} complex={is_complex} "
        f"google={'ready' if google_ready else 'no'} proxy={'yes' if proxies else 'no'}"
    )

    async with AsyncSession(impersonate="chrome131") as session:
        # 1) Google CSE for complex (or always if configured)
        if google_ready and (is_complex or _USE_GOOGLE_FOR_COMPLEX):
            if is_complex:
                log.info("[dork] complex query detected — using Google CSE")
                raw_urls = await _google_cse_search(session, query, max_results=100)

        # 2) Fallback to DDG/Bing if Google returned nothing
        if not raw_urls:
            for engine in ("ddg-lite", "ddg-html", "bing", "brave"):
                log.info(f"[dork] trying engine: {engine}")
                urls = await _run_engine(session, engine, query, max_pages, proxies)
                raw_urls.extend(urls)

                if on_progress:
                    try:
                        await on_progress(engine, len(urls))
                    except Exception:
                        pass

                if len(raw_urls) >= 20:
                    break

    # 3) Dedup by root domain
    for u in raw_urls:
        root = _root_domain(u)
        if _is_blocked(root):
            continue
        if root in seen_domains:
            continue
        seen_domains.add(root)
        clean_urls.append(u)

    log.info(f"[dork] done: {len(clean_urls)} unique URLs (from {len(raw_urls)} raw)")
    return clean_urls


if __name__ == "__main__":
    import sys

    q = sys.argv[1] if len(sys.argv) > 1 else "shopify"
    px = sys.argv[2] if len(sys.argv) > 2 else None

    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    urls = asyncio.run(scrape_dork(q, proxy=px, max_pages=3))
    print(f"\n=== {len(urls)} URLs ===")
    for u in urls[:30]:
        print(" ", u)   