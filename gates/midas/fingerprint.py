"""fingerprint.py — device / browser fingerprint per account (permanent)."""
import hashlib
import random


def device_id_for(seed: str) -> str:
    """Deterministic 30-digit device_id from an email/seed."""
    h = hashlib.sha256(seed.encode()).hexdigest()
    digits = "".join(c for c in h if c.isdigit())[:30].ljust(30, "0")
    return digits


def browser_info_for(seed: str, ua: str, lang: str = "en") -> str:
    """Deterministic browser_info from seed (same account = same fingerprint)."""
    h = hashlib.sha256((seed + "bri").encode()).hexdigest()
    prefix = "".join(c for c in h if c.isdigit())[:30].ljust(30, "0")
    return f"{prefix},linux armv81,true,,{ua},{device_id_for(seed)},{lang}"


def forter_token() -> str:
    """Random forterToken cookie value (best-effort — real Forter is server-side)."""
    hexpart = "".join(random.choices("0123456789abcdef", k=32))
    import time
    ts = int(time.time() * 1000)
    return f"{hexpart}_{ts}_72_UDAD43b-mnts-a9-d2_27ck_"


def uuid35() -> str:
    return "".join(str(random.randint(0, 9)) for _ in range(35))