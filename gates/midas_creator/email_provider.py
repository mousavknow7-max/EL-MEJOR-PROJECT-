"""email_provider.py — temp inboxes via mail.tm (free API, no key)."""
import requests
import random
import string
import time


class MailTM:
    BASE = "https://api.mail.tm"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36",
            "Accept": "application/json",
        })
        self._domains = None
        self._token = None
        self._address = None
        self._password = None

    def _get_domains(self):
        if self._domains:
            return self._domains
        r = self.session.get(f"{self.BASE}/domains", timeout=15)
        r.raise_for_status()
        self._domains = [d["domain"] for d in r.json()["hydra:member"]
                         if d.get("isActive")]
        return self._domains

    def create_inbox(self, prefix=None):
        """Create a new inbox. Returns (address, password)."""
        domains = self._get_domains()
        if not domains:
            raise RuntimeError("no mail.tm domains available")
        domain = random.choice(domains)
        if not prefix:
            prefix = "".join(random.choices(
                string.ascii_lowercase + string.digits, k=12))
        address = f"{prefix}@{domain}"
        password = "".join(random.choices(
            string.ascii_letters + string.digits, k=16))

        r = self.session.post(
            f"{self.BASE}/accounts",
            json={"address": address, "password": password},
            timeout=15,
        )
        if r.status_code not in (201, 200):
            raise RuntimeError(f"create_inbox failed: {r.status_code} {r.text[:200]}")

        self._address = address
        self._password = password
        self._login()
        return address, password

    def _login(self):
        r = self.session.post(
            f"{self.BASE}/token",
            json={"address": self._address, "password": self._password},
            timeout=15,
        )
        r.raise_for_status()
        self._token = r.json()["token"]
        self.session.headers["Authorization"] = f"Bearer {self._token}"

    def list_messages(self):
        if not self._token:
            raise RuntimeError("no inbox — call create_inbox first")
        r = self.session.get(f"{self.BASE}/messages", timeout=15)
        r.raise_for_status()
        return r.json().get("hydra:member", [])

    def get_message(self, msg_id):
        r = self.session.get(f"{self.BASE}/messages/{msg_id}", timeout=15)
        r.raise_for_status()
        return r.json()

    def wait_for_message(self, from_contains="midas", timeout=120, poll=5):
        """Block until a message from Midas arrives. Returns full message dict."""
        deadline = time.time() + timeout
        seen = set()
        while time.time() < deadline:
            try:
                msgs = self.list_messages()
            except Exception:
                time.sleep(poll)
                continue
            for m in msgs:
                if m["id"] in seen:
                    continue
                sender = (m.get("from") or {}).get("address", "").lower()
                if from_contains in sender or "midas" in sender:
                    seen.add(m["id"])
                    return self.get_message(m["id"])
            time.sleep(poll)
        return None

    def extract_otp(self, message):
        """Extract 4-8 digit code from message text/html."""
        import re
        body = (message.get("text") or "") + "\n" + \
               "\n".join(p.get("html", [""])[0] if isinstance(p.get("html"), list)
                         else (message.get("html") or [""])[0]
                         for p in message.get("html", []) if p) if message.get("html") else ""
        text = (message.get("text") or "") + " " + str(message.get("html") or "")
        m = re.search(r"\b(\d{4,8})\b", text)
        return m.group(1) if m else None

    def extract_link(self, message, contains="verify"):
        import re
        text = (message.get("text") or "") + " " + str(message.get("html") or "")
        for url in re.findall(r'https?://[^\s<>"\')]+', text):
            if contains.lower() in url.lower() or "midas" in url.lower():
                return url
        return None