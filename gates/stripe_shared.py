"""
stripe_shared.py — helpers مشتركة للـ 4 بوابات stripe.
مستمدة من mmm/chk.py — response detection أنضف، billing عشوائي، extraction بأكثر fallback.
"""
import random
import re

# ─── CCN (بطاقة حيّة + CVV غلط = HIT) ───
CCN_PATTERNS = [
    r"incorrect[_ ]cvc", r"invalid[_ ]cvc", r"cvc[_ ]check:\s*fail",
    r"cvv[_ ]decline", r"wrong[_ ]cvc", r"cvc[_ ]failure",
    r"incorrect[_ ]cvv", r"invalid[_ ]cvv", r"wrong[_ ]cvv",
    r"security code is incorrect", r"security code is invalid",
    r"cvc mismatch", r"cvv mismatch", r"card's security code is incorrect",
]

# ─── نجاح (البطاقة اتضافت) ───
APPROVED_PATTERNS = [
    r"payment method added", r"added successfully",
    r"payment method successfully", r"succeeded",
    r"nice! new payment method", r"card added", r"authorized", r"approved",
]

# ─── OTP / 3DS ───
OTP_PATTERNS = [r"requires[_ ]action", r"3d[_ ]?secure", r"\b3ds\b", r"authentication[_ ]required"]

# ─── حالات أخرى ───
INSUFFICIENT_PATTERNS = [r"insufficient[_ ]funds"]
EXPIRED_PATTERNS = [r"expired[_ ]card", r"card[_ ]expired", r"\bexpired\b"]
INCORRECT_NUMBER_PATTERNS = [r"your card number is incorrect", r"incorrect[_ ]number"]


def classify_stripe_response(text: str) -> tuple[str, str]:
    """
    Returns (result_type, message).
    result_type ∈ CHARGE | CCN | OTP | INSUFFICIENT_FUNDS | EXPIRED | INCORRECT_NUMBER | DECLINED | ERROR
    """
    if not text:
        return "ERROR", "Empty response"

    # استخرج "message":"..." لو الرد AJAX JSON
    m = re.search(r'"message"\s*:\s*"([^"]+)"', text)
    if m:
        text = m.group(1)

    t = text.lower()

    if any(re.search(p, t) for p in OTP_PATTERNS):
        return "OTP", "3DS Required 🔑"

    if any(re.search(p, t) for p in APPROVED_PATTERNS):
        return "CHARGE", "Payment Method added ✅"

    if any(re.search(p, t) for p in CCN_PATTERNS):
        return "CCN", text[:150]

    if any(re.search(p, t) for p in INCORRECT_NUMBER_PATTERNS):
        return "INCORRECT_NUMBER", text[:150]

    if any(re.search(p, t) for p in INSUFFICIENT_PATTERNS):
        return "INSUFFICIENT_FUNDS", "Insufficient Funds ❎"

    if any(re.search(p, t) for p in EXPIRED_PATTERNS):
        return "EXPIRED", "Card Expired ❎"

    return "DECLINED", text[:150]


# ─── Billing عشوائي (نسبة قبول أعلى، كشف أقل) ───
BILLING_OPTIONS = [
    {"postal_code": "10001", "country": "US"},
    {"postal_code": "10080", "country": "US"},
    {"postal_code": "1000",  "country": "PH"},
    {"postal_code": "1100",  "country": "PH"},
    {"postal_code": "6000",  "country": "PH"},
]


def random_billing() -> dict:
    return random.choice(BILLING_OPTIONS)


# ─── Extraction patterns (multi-fallback زي chk.py) ───
PK_PATTERNS = [
    r'(pk_live_[A-Za-z0-9_-]{24,})',
    r'(pk_test_[A-Za-z0-9_-]{24,})',
    r'"key"\s*:\s*"(pk_(?:live|test)_[^"]+)"',
    r'"publishableKey"\s*:\s*"(pk_(?:live|test)_[^"]+)"',
]

ACCT_PATTERNS = [
    r'(acct_[A-Za-z0-9_-]+)',
    r'"accountId"\s*:\s*"(acct_[a-zA-Z0-9]+)"',
]

NONCE_PATTERNS = [
    r'"createAndConfirmSetupIntentNonce"\s*:\s*"([^"]+)"',
    r'"createSetupIntentNonce"\s*:\s*"([^"]+)"',
    r'"add_card_nonce"\s*:\s*"([^"]+)"',
    r'woocommerce_tokenization_form_params\s*=\s*\{.*?"nonce":"([^"]+)"',
]


def extract_first(text: str, patterns: list) -> str | None:
    """Returns first regex match from list of patterns."""
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1)
    return None