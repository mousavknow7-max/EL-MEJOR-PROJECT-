
"""player_verify.py — verify activity of players in player.txt.

Method: run Midas order-create (step7.3) with a test card.
  - QUERY_ROLE_INFO_ERROR / "last logout time exceeds"  → DEAD, remove
  - order_no returned (payment_order_id set)             → ACTIVE, keep
  - any other error                                       → retry / skip

Activity check stops BEFORE card-payment (step7.4), so no card is
actually charged. The test card is never sent to the acquirer.

Usage:
    python player_verify.py --region eg
    python player_verify.py --region eg --dry-run
    python player_verify.py --region eg --max 100
"""

import os as _os
_os.chdir(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_os.path.join(_ROOT, "data") if _os.path.isdir(_os.path.join(_ROOT, "data")) else _ROOT)
import argparse
import logging
import sys
import time

from gates.midas.pubg import (
    Midas, get_next_awake_midas_account,
    load_players_txt, remove_player_from_txt,
    _REGION_CURRENCY,
)

log = logging.getLogger("verify")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")

# Card that will never authorize. Used only for order-create probe.
TEST_CARD = {
    "number": "4000000000000002",
    "expiry": "12/30", "cvv": "123",
    "first_name": "Verify", "last_name": "Test",
    "email": "v@t.com",
}


def _is_dead_msg(text):
    low = (text or "").lower()
    return ("query_role_info_error" in low
            or "last logout time exceeds" in low
            or "role info error" in low)


def verify_one(player, account, region, proxy_str=None):
    """Returns 'active' | 'dead' | 'error'."""
    region_lc = region.lower()

    pd = dict(player)
    pd.setdefault("game_openid", pd.get("openid"))
    pd.setdefault("role_id", pd.get("openid"))
    pd.setdefault("server_id", pd.get("zoneid", "1"))
    pd["region"] = region_lc.upper()
    pd["currency"] = _REGION_CURRENCY.get(region_lc, "USD")
    pd["username"] = "Player"
    pd.setdefault("muid", "U" + "".join(
        str(__import__("random").randint(0, 9)) for _ in range(19)))

    try:
        m = Midas(account, pd, TEST_CARD, proxy_str)
        if not m.step0_create_session(): return "error"
        if not m.step1_login():           return "error"
        if not m.step2_ctoken():          return "error"

        m.step3_getcharac()

        # banned check
        info = m.player.get("_last_getcharac") or {}
        if info.get("is_ban") is True:
            return "dead"

        if not m.step4_shelves():         return "error"
        m.step5_merchant()
        if not m.step6_payment_page():    return "error"

        # ── call 7.1 (contract) + 7.2 (pci_hash) so order-create has proper
        # extend obj. Uses TEST_CARD which never gets charged (we stop
        # before 7.4 card-payment).
        # monkey-patch _classify_midas? No — just call step7_pay and
        # intercept before card-payment. We add a flag to skip card-payment.
        # Simplest: call step7_pay with a short-circuit on order success.

        # 7.1 contract (best-effort)
        try:
            from gates.midas.pubg import Crypto, _strip_jsonp
            import json as _json
            pagetoken = m.s.cookies.get("pagetoken", "")
            referer = (f"{__import__('midas_gate').BASE}/h5/overseah5/views/creditcard/index.html"
                       f"?paramsToken={m.params_token}")
            cencrypt = Crypto.aes(
                Crypto.decrypt(m.new_ctoken)[:32],
                _json.dumps({"appid": __import__("midas_gate").APP_ID,
                             "pagetoken": pagetoken}, separators=(',', ':')))
            r = m.s.get(f"{__import__('midas_gate').BASE}/h5/overseah5/creditcard/contract",
                        params={"encrypt_msg": cencrypt, "ctoken_ver": "1.0.1",
                                "ctoken": m.new_ctoken},
                        headers={"Referer": referer, "Accept": "application/json"},
                        timeout=20)
            cj = r.json()
            d = cj.get("data") or []
            if isinstance(d, list) and d:
                m.contract_id = d[0].get("contract_id")
        except Exception:
            pass

        # 7.2 pci_hash — generates card_hash from TEST_CARD
        pci_keys = ["openid", "openkey", "session_id", "session_type", "zoneid",
                    "txn_id", "bill_no", "action", "card_no"]
        now_ms = str(int(__import__("time").time() * 1000))
        inner = {"openid": "", "openkey": "nokey",
                 "session_id": "hy_gameid", "session_type": "st_dummy",
                 "zoneid": "1", "txn_id": "", "bill_no": "",
                 "action": "pci_hash", "card_no": TEST_CARD["number"]}
        inner_str = "&".join(f"{k}={inner.get(k,'')}" for k in pci_keys)
        enc_hex = __import__("midas_gate").Crypto.midaspay_encrypt_str(inner_str, sandbox=False)
        cb = "jsonp__h5pay" + now_ms[-8:]
        try:
            r = m.s.get(
                f"https://sgapi.midasbuy.com/v1/r/{__import__('midas_gate').APP_ID}/get_overseas_payinfo",
                params={"appid": __import__("midas_gate").APP_ID,
                        "cgi_url": "sgapi.midasbuy.com",
                        "pf": "mds_android_browser-v3-android-midasweb-midasbuy-self.midasbuy_saas",
                        "pfkey": "pfkey", "from_h5": "1", "sandbox": "",
                        "session_token": now_ms, "r": f"{__import__('random').random():.16f}",
                        "format": cb, "encrypt_msg": enc_hex,
                        "msg_len": str(len(inner_str))},
                headers={"Referer": referer}, timeout=30)
            pj = _json.loads(_strip_jsonp(r.text))
            if pj.get("ret") == 0:
                m.card_hash = pj.get("card_hash")
                m.card_mask = pj.get("card_mask") or pj.get("cardbin")
        except Exception as e:
            log.warning(f"  pci_hash failed: {str(e)[:80]}")
        if not m.card_hash:
            return "error"

        # now do 7.3 order-create with proper extend
        new_session_key = __import__("midas_gate").Crypto.decrypt(m.new_ctoken)[:32]
        pagetoken = m.s.cookies.get("pagetoken", "")
        referer = (f"{__import__('midas_gate').BASE}/h5/overseah5/views/creditcard/index.html"
                   f"?paramsToken={m.params_token}")

        # skip 7.1 + 7.2 — they only matter for card-payment, order works without
        # 7.3: order create
        import json as _json
        from urllib.parse import urlparse, parse_qs
        from gates.midas.pubg import Crypto, _strip_jsonp, _obj2qs, APP_ID

        real_openid = m.player.get("pubg_openid") or m.player["game_openid"]
        order_payload = {
            "type": "save", "buytype": "save", "appid": APP_ID,
            "overseas_cmd": "order",
            "pay_method": "os_midaspay:3",
            "channel": "os_midaspay_creditcard",
            "subchannel": "creditcard",
            "subchannel_name": "os_midaspay_creditcard",
            "currency_type": m.player["currency"],
            "country": m.player["region"],
            "productid": m.shelf_id,
            "shelf_product_id": m.shelf_id,
            "shop_id": "midasbuy", "platform": "android",
            "isShelfRule": "1", "zoneid": m.player["zoneid"],
            "server_id": m.player["server_id"],
            "charac_no": m.player["role_id"],
            "email": account["email"],
            "dataType": "json", "use_json": "1",
            "extend": {
                "CardNum": m.card_hash,
                "CardMd5": __import__("hashlib").md5(m.card_hash.encode()).hexdigest(),
                "Cardbin": m.card_mask or "",
                "CardMask": m.card_mask or "",
                "CVC": TEST_CARD["cvv"],
                "ExpiryMonth": TEST_CARD["expiry"].split("/")[0],
                "ExpiryYear": "20" + TEST_CARD["expiry"].split("/")[1],
                "Email": TEST_CARD["email"],
                "FirstName": TEST_CARD["first_name"],
                "LastName": TEST_CARD["last_name"],
                "FullName": "Verify Test",
                "BillingAddressCountry": m.player["region"],
                "BillingAddressCity": "N/A",
                "BillingAddressHouseNumberOrName": "1",
                "BillingAddressPostalCode": "00000",
                "BillingAddressStateOrProvince": "N/A",
                "BillingAddressStreet": "N/A", "Telephone": "",
                "ContractEntityId": "midasbuy_simple_sign",
            },
            "browserinfo": "{}",
            "drm_info": {"groupid": "check_in", "area": "Africa",
                         "country": m.player["region"], "muid": m.player["muid"],
                         "version": "3.0", "midasbuyArea": "Africa"},
            "mp_token": m.mp_token or "",
            "wf_info": {
                "client_type": "web",
                "origin": "https://www.midasbuy.com/",
                "return_url": "https://www.midasbuy.com/h5/overseah5/views/creditcard/nodehandler.html",
                "payment_order_id": "", "brand": "visa",
            },
            "cgi_extend": {
                "cybs_fp": "", "payment_order_id": "",
                "productid": m.shelf_id, "ca": m.ca, "num": "1",
            },
            "product_num": "1", "producttype": "", "provide_type": "",
            "purchase_type": "", "service_code": "",
            "timezoneOffset": -180, "need_login": 1,
            "selected_brand": "visa", "pagetoken": pagetoken,
            "openid": real_openid,
            "sessionToken": m.s.cookies.get("UUID", ""),
            "promotions": "[]", "channel_promotion_list": "",
            "p_type": "", "product_list": "",
            "session_id": "hy_gameid", "session_type": "st_dummy",
            "sandbox": "", "app_metadata": "",
            "cardExtendInfo": {},
        }
        enc = Crypto.aes(new_session_key,
                         _json.dumps(order_payload, separators=(',', ':')))
        r = m.s.post(
            f"{__import__('midas_gate').BASE}/h5/overseah5/creditcard/mobile_overseas_common",
            data={"encrypt_msg": enc, "ctoken_ver": "1.0.1",
                  "ctoken": m.new_ctoken},
            headers={"Content-Type": "application/x-www-form-urlencoded",
                     "Origin": __import__('midas_gate').BASE,
                     "Referer": referer, "x-request-env": "online"},
            timeout=30)

        order_j = _json.loads(_strip_jsonp(r.text))
        msg = (order_j.get("msg") or "").lower()
        err = (order_j.get("err_code") or "").upper()

        if _is_dead_msg(msg) or "QUERY_ROLE_INFO_ERROR" in err:
            return "dead"
        if "choose another region" in msg:
            return "error"  # region mismatch, not activity
        if order_j.get("ret") in (0, "0") and (
                (order_j.get("orderInfo") or {}).get("order_no")
                or (order_j.get("data") or {}).get("payment_order_id")):
            return "active"
        return "error"

    except Exception as e:
        log.warning(f"  err: {str(e)[:100]}")
        return "error"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="eg")
    ap.add_argument("--proxy", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max", type=int, default=0)
    args = ap.parse_args()

    players = load_players_txt()
    if not players:
        log.error("player.txt empty")
        sys.exit(1)
    if args.max:
        players = players[:args.max]

    log.info(f"Verifying {len(players)} players (region={args.region})")

    alive, dead, errors = [], [], []

    for i, p in enumerate(players, 1):
        acc_str = get_next_awake_midas_account()
        if not acc_str or ":" not in acc_str:
            log.warning("no accounts left")
            break
        em, pw = acc_str.split(":", 1)
        account = {"email": em.strip(), "password": pw.strip()}

        status = verify_one(p, account, args.region, args.proxy)
        oid = p["openid"]

        if status == "active":
            alive.append(oid)
            log.info(f"[{i}/{len(players)}] ✓ {oid} ACTIVE")
        elif status == "dead":
            dead.append(oid)
            log.warning(f"[{i}/{len(players)}] ✗ {oid} DEAD")
            if not args.dry_run:
                remove_player_from_txt(oid)
        else:
            errors.append(oid)
            log.warning(f"[{i}/{len(players)}] ? {oid} ERR")

        import random as _r
        time.sleep(2.5 + _r.uniform(0, 1.5))  # 2.5-4s jittered

    log.info(f"\n{'='*50}")
    log.info(f"ACTIVE : {len(alive)}")
    log.info(f"DEAD   : {len(dead)}" + (" (removed)" if not args.dry_run else " (dry)"))
    log.info(f"ERROR  : {len(errors)}")
    log.info(f"{'='*50}")


if __name__ == "__main__":
    main()