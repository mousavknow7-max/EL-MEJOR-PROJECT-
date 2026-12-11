"""midas_config.py — المصدر الوحيد لدولة/لغة/منتج بوابة Midas.

الأولوية: player[...] > env > midas_config.json > الافتراضي.
set_country("il") / set_product("30_coins_vip") بتكتبوا الملف فوراً.
"""
import json, os, threading

CONFIG_FILE = os.environ.get("MIDAS_CONFIG_FILE", "midas_config.json")
_DEFAULTS = {"country": "eg", "language": "ar", "product": "60_coins_vip"}
_lock = threading.Lock()
_cache = None


def _load() -> dict:
    global _cache
    if _cache is not None:
        return _cache
    data = dict(_DEFAULTS)
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data.update(json.load(f) or {})
    except Exception:
        pass
    if os.environ.get("MIDAS_COUNTRY"):
        data["country"] = os.environ["MIDAS_COUNTRY"]
    if os.environ.get("MIDAS_LANGUAGE"):
        data["language"] = os.environ["MIDAS_LANGUAGE"]
    if os.environ.get("MIDAS_PRODUCT"):
        data["product"] = os.environ["MIDAS_PRODUCT"]
    data["country"]  = str(data.get("country")  or "eg").strip().lower()
    data["language"] = str(data.get("language") or "ar").strip().lower()
    data["product"]  = str(data.get("product")  or "60_coins_vip").strip().lower()
    _cache = data
    return _cache


def get_country() -> str:
    return _load()["country"]


def get_language() -> str:
    return _load()["language"]


def get_product() -> str:
    return _load()["product"]


def set_country(code: str) -> str:
    code = str(code or "").strip().lower()
    if len(code) != 2 or not code.isalpha():
        raise ValueError(f"invalid country code: {code!r}")
    _update(country=code)
    return code


def set_language(lang: str) -> str:
    lang = str(lang or "").strip().lower()
    if not lang:
        raise ValueError("language required")
    _update(language=lang)
    return lang


def set_product(prod: str) -> str:
    prod = str(prod or "").strip().lower()
    if not prod:
        raise ValueError("product required")
    _update(product=prod)
    return prod


def _update(**kw):
    global _cache
    with _lock:
        data = dict(_load())
        data.update(kw)
        _cache = data
        tmp = CONFIG_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, CONFIG_FILE)
        except Exception:
            pass


def reload_config() -> dict:
    global _cache
    _cache = None
    return _load()