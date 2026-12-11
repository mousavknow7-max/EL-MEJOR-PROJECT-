"""explorer.py — capture the real register flow with a real browser.

Usage:
  pip install playwright
  playwright install chromium
  python -m midas_creator.explorer --country eg

Output: midas_creator/register_flow.json (all POSTs + responses)
"""
import argparse
import asyncio
import json
import time
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("Install: pip install playwright && playwright install chromium")
    raise


OUT = Path(__file__).parent / "register_flow.json"


async def capture(country: str, headless: bool = False, timeout: int = 300):
    """Opens Midas register page. YOU complete registration manually.
       Script captures every POST and its response."""

    flow = {"requests": [], "started": int(time.time())}

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        ctx = await browser.new_context(
            user_agent=("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/152.0.0.0 Mobile Safari/537.36"),
            viewport={"width": 412, "height": 915},
            locale="en-US",
        )
        page = await ctx.new_page()

        # Hook request events
        async def on_request(request):
            if request.method not in ("POST", "PUT"):
                return
            url = request.url
            if "/midas/usc/v1/" not in url and "/interface/" not in url:
                return
            entry = {
                "url": url,
                "method": request.method,
                "headers": dict(request.headers),
                "post_data": request.post_data,
                "ts": int(time.time()),
            }
            flow["requests"].append(entry)
            print(f"[CAPTURE] {request.method} {url}")

        async def on_response(response):
            req = response.request
            if req.method not in ("POST", "PUT"):
                return
            url = req.url
            if "/midas/usc/v1/" not in url:
                return
            # attach response to the matching entry
            for entry in flow["requests"]:
                if entry["url"] == url and "response" not in entry:
                    try:
                        body = await response.text()
                        entry["response"] = {
                            "status": response.status,
                            "body": body[:2000],
                        }
                    except Exception:
                        pass
                    break

        page.on("request", on_request)
        page.on("response", on_response)

        # navigate to login page (has "Register" link)
        login_url = f"https://www.midasbuy.com/midasbuy/{country}/login?lang=en"
        print(f"[EXPLORER] opening {login_url}")
        await page.goto(login_url, wait_until="domcontentloaded")

        print("\n" + "=" * 60)
        print("ACTION REQUIRED:")
        print("1. Click 'Register' / 'Sign up' on the page")
        print("2. Enter a REAL email you can check (mail.tm account, Gmail, etc.)")
        print("3. Enter a password, complete any CAPTCHA")
        print("4. Submit, verify email if needed")
        print("5. Wait until you're logged in, then close the browser")
        print("=" * 60 + "\n")

        try:
            await page.wait_for_timeout(timeout * 1000)
        except Exception:
            pass

        await browser.close()

    flow["ended"] = int(time.time())
    OUT.write_text(json.dumps(flow, indent=2, ensure_ascii=False))

    n = len(flow["requests"])
    print(f"\n[EXPLORER] captured {n} POST requests → {OUT}")

    # quick analysis
    print("\n" + "=" * 60)
    print("CAPTURED ENDPOINTS:")
    seen = set()
    for entry in flow["requests"]:
        key = entry["url"].split("?")[0]
        if key in seen:
            continue
        seen.add(key)
        status = entry.get("response", {}).get("status", "?")
        print(f"  {entry['method']} {key}  →  {status}")
    print("=" * 60)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", default="eg", help="eg / il / us ...")
    ap.add_argument("--headless", action="store_true", help="run without UI")
    ap.add_argument("--timeout", type=int, default=300,
                    help="seconds to wait for manual registration")
    args = ap.parse_args()

    asyncio.run(capture(args.country, args.headless, args.timeout))