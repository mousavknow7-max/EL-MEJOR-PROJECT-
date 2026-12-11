"""registrar.py — register one Midas account end-to-end.

Flow (based on emaillogin pattern — confirm with explorer):
  step0: GET  /midasbuy/{country}/buy/pubgm         → cookies
  step1: GET  /midasbuy/{country}/login             → ctoken, pk, sigKey, csrftoken
  step2: POST /midas/usc/v1/.../send_email_code     → trigger OTP (if required)
  step3: poll mail.tm for OTP                        → extract code
  step4: POST /midas/usc/v1/.../emailregister       → register with OTP
  step5: verify login works                          → sanity check

Returns: {"email": ..., "password": ..., "ok": True|False, "error": ...}
"""
import base64
import hashlib
import json
import random
import re
import time
import urllib.parse

from curl_cffi import requests as curl_requests
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util.Padding import pad, unpad

from .email_provider import MailTM
from .fingerprint import device_id_for, browser_info_for, forter_token, uuid35


APP_ID = "1450015065"
BASE = "https://www.midasbuy.com"
UA = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/152.0.0.0 Mobile Safari/537.36")
DK = bytes.fromhex(
    "e044ac6cda6be680b412e4437a20b9541709228fbbed7bf8af6731a01f9f0bca")
IV = b"1234567890123456"


def _decrypt(ct):
    return unpad(AES.new(DK, AES.MODE_CBC, iv=IV)
                 .decrypt(bytes.fromhex(ct)), 16)


def _rsa_b64(pk_b64, text):
    key = RSA.import_key(base64.b64decode(pk_b64))
    return base64.b64encode(
        PKCS1_v1_5.new(key).encrypt(text.encode())).decode()


def _aes(key, text):
    if len(key) > 32:
        key = key[:32]
    if isinstance(text, str):
        text = text.encode("utf-8")
    return base64.b64encode(
        AES.new(key, AES.MODE_CBC, iv=IV).encrypt(pad(text, 16))).decode()


def _sig(data, sk, ts):
    raw = json.dumps(data, separators=(",", ":")) + sk + str(ts)
    return hashlib.sha256(raw.encode()).hexdigest()


class Registrar:
    def __init__(self, proxy_str=None, country="eg"):
        self.country = country.lower()
        self.proxy_str = proxy_str
        self.mail = MailTM()
        self.s = None
        self.ctoken = None
        self.session_key = None
        self.sig_key = ""
        self.csrftoken = ""
        self.pubkey = ""

    def _new_session(self):
        kwargs = {"impersonate": "chrome120"}
        if self.proxy_str:
            kwargs["proxies"] = self._fmt_proxy(self.proxy_str)
        self.s = curl_requests.Session(**kwargs)
        self.s.headers.update({
            "User-Agent": UA,
            "Accept-Language": "en-US,en;q=0.9",
            "sec-ch-ua": '"Chromium";v="120", "Not_A Brand";v="8"',
            "sec-ch-ua-mobile": "?1",
            "sec-ch-ua-platform": '"Android"',
        })

    def _fmt_proxy(self, proxy_str):
        s = proxy_str.strip()
        if "://" in s:
            return {"http": s, "https": s}
        parts = s.split(":")
        if len(parts) == 4:
            ip, port, u, pw = parts
            url = f"http://{urllib.parse.quote(u, safe='')}:{urllib.parse.quote(pw, safe='')}@{ip}:{port}"
            return {"http": url, "https": url}
        if len(parts) == 2:
            url = f"http://{parts[0]}:{parts[1]}"
            return {"http": url, "https": url}
        return None

    def _step0_cookies(self, email):
        try:
            self.s.get(f"{BASE}/midasbuy/{self.country}/buy/pubgm?lang=en",
                       timeout=30)
        except Exception as e:
            return str(e)

        dev = device_id_for(email)
        self.s.cookies.set("midasbuyDeviceId", dev, domain=".midasbuy.com")
        self.s.cookies.set("forterToken", forter_token(), domain=".midasbuy.com")
        self.s.cookies.set("UUID", uuid35(), domain=".midasbuy.com")

        for k, v in [
            ("country", self.country), ("select_country", self.country),
            ("shopcode", "midasbuy"), ("select_cookie", "1"),
            ("cookie_control", "1|1|1"),
            ("lc_prefer", json.dumps({self.country: "en", "us": "en"})),
        ]:
            self.s.cookies.set(k, v, domain=".midasbuy.com")

        for path in [f"/midasbuy/{self.country}",
                     f"/midasbuy/{self.country}/buy/pubgm"]:
            try:
                self.s.get(f"{BASE}{path}", timeout=15)
                time.sleep(0.3)
            except Exception:
                pass
        return True

    def _step1_fetch_ctoken(self):
        try:
            r = self.s.get(
                f"{BASE}/midasbuy/{self.country}/login",
                headers={"referer": f"{BASE}/midasbuy/{self.country}/buy/pubgm"},
                timeout=30)
        except Exception as e:
            return str(e)

        html = r.text
        ct = re.search(r'xMidasToken[^>]*value="([^"]*)"', html)
        pk = re.search(r'goPublicKey\s*=\s*"([^"]*)"', html)
        sk = re.search(r'sigKey"\s*:\s*"([^"]*)"', html)
        cs = re.search(r'csrftoken[^>]*value="([^"]*)"', html)
        if not ct or not pk:
            return "parse failed"
        self.ctoken = ct.group(1)
        self.session_key = _decrypt(self.ctoken)[:32]
        self.sig_key = sk.group(1) if sk else ""
        self.csrftoken = cs.group(1) if cs else ""
        self.pubkey = pk.group(1)
        return True

    def _post_signed(self, path, payload, referer=None):
        """POST {encrypt_msg, ctoken} with Csrftokenv2 headers."""
        ts = int(time.time())
        body = json.dumps({
            "encrypt_msg": _aes(self.session_key,
                                json.dumps(payload, separators=(",", ":"))),
            "ctoken_ver": "1.0.1",
            "ctoken": self.ctoken,
        }).encode()
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json;charset=UTF-8",
            "Csrftokentime": str(ts),
            "Csrftokenv2": _sig(payload, self.sig_key, ts),
            "Origin": BASE,
            "Referer": referer or f"{BASE}/midasbuy/{self.country}/login",
            "versions": "v0.0.0-init",
            "User-Agent": UA,
            "x-request-env": "online",
        }
        r = self.s.post(f"{BASE}{path}", data=body, headers=headers, timeout=30)
        try:
            return r.json()
        except Exception:
            return {"_raw": r.text[:500], "_status": r.status_code}

    def _step2_send_code(self, email):
        """Placeholder — path confirmed after explorer run."""
        # Most likely: /midas/usc/v1/.../send_email_code
        # The exact path will be in register_flow.json
        payload = {
            "email": email,
            "type": "register",
            "country": self.country.upper(),
            "csrftoken": self.csrftoken,
            "endpoint_type": "h5",
            "action": "send_code",
        }
        return self._post_signed("/midas/usc/v1/123123/send_email_code",
                                 payload)

    def _step3_wait_otp(self):
        msg = self.mail.wait_for_message(timeout=180)
        if not msg:
            return None
        return self.mail.extract_otp(msg)

    def _step4_register(self, email, password, otp, browser_info):
        payload = {
            "email": email,
            "password": _rsa_b64(self.pubkey, password),
            "code": otp or "",
            "type": "email",
            "country": self.country.upper(),
            "csrftoken": self.csrftoken,
            "browser_info": urllib.parse.quote(browser_info),
            "endpoint_type": "h5",
            "action": "register",
        }
        return self._post_signed("/midas/usc/v1/123123/emailregister",
                                 payload)

    def _step5_verify_login(self, email, password):
        """Try logging in with the new credentials."""
        return self._post_signed(
            "/midas/usc/v1/123123/emaillogin",
            {
                "password": _rsa_b64(self.pubkey, password),
                "username": email, "type": "email",
                "isrememberme": 1, "country": self.country.upper(),
                "csrftoken": self.csrftoken,
                "browser_info": "",
                "endpoint_type": "h5",
                "action": "login",
            },
        )

    def register(self):
        """Full flow. Returns {email, password, ok, error}."""
        t0 = time.time()

        # 1. inbox
        email, password = self.mail.create_inbox()
        print(f"[registrar] inbox: {email}")

        # 2. session
        self._new_session()
        r = self._step0_cookies(email)
        if r is not True:
            return {"email": email, "password": password, "ok": False,
                    "error": f"step0: {r}"}

        r = self._step1_fetch_ctoken()
        if r is not True:
            return {"email": email, "password": password, "ok": False,
                    "error": f"step1: {r}"}

        # 3. trigger OTP (if the endpoint exists; may be unnecessary)
        send = self._step2_send_code(email)
        print(f"[registrar] send_code: {str(send)[:200]}")

        # 4. wait for OTP
        otp = None
        if send.get("ret") == 0:
            otp = self._step3_wait_otp()
            print(f"[registrar] OTP: {otp}")

        # 5. register
        bi = browser_info_for(email, UA)
        reg = self._step4_register(email, password, otp, bi)
        print(f"[registrar] register: {str(reg)[:300]}")

        if reg.get("ret") not in (0, "0"):
            return {"email": email, "password": password, "ok": False,
                    "error": f"register ret={reg.get('ret')} msg={reg.get('msg','')}"}

        # 6. verify
        login = self._step5_verify_login(email, password)
        ok = login.get("ret") == 0

        return {
            "email": email,
            "password": password,
            "ok": ok,
            "error": "" if ok else f"login ret={login.get('ret')}",
            "elapsed": int(time.time() - t0),
        }