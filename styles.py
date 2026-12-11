import re

# ══════════════════════════════════════════════════════════════
#  Premium Emoji IDs (Telegram)
# ══════════════════════════════════════════════════════════════
PREMIUM_EMOJI_IDS = {
    "✅": "5888604607554262373",
    "🔥": "6172325362534451286",
    "❌": "5042112436648281096",
    "⚡": "5890854405913188093",
    "💳": "5472250091332993630",
    "💠": "6172325362534451286",
    "📝": "5409048419211682843",
    "🌐": "5447410659077661506",
    "🎯": "5461151367559141950",
    "🤖": "5282897537441747044",
    "🤵": "5891075227361746243",
    "💰": "5971944878815317190",
    "⏸️": "6001440193058444284",
    "▶️": "6285315214673975495",
    "🛑": "6267262260243076354",
    "📊": "5231200819986047254",
    "📦": "6066395745139824604",
    "📋": "5974235702701853774",
    "🔄": "5226702984204797593",
    "⏳": "5382194935057372936",
    "🚀": "6282977077427702833",
    "⚠️": "5420323339723881652",
    "💎": "5427168083074628963",
    "👑": "5891075227361746243",
    "🛡️": "5251203410396458957",
    "🏦": "5332455502917949981",
    "💸": "5472030678633684592",
    "❎": "5042112436648281096",
    "🔑": "6267039884016358504",
    "👋": "6267019543051244106",
    "✨": "5452069934089641166",
    "🌍": "5285452600601237916",
    "⏱️": "5382194935057372936",
    "🛍️": "6321225560789877992",
    "⛔": "5210908980708121730",
    "🏧": "5226656353744862682",
    "👤": "5373012449597335010",
}


# ══════════════════════════════════════════════════════════════
#  Unicode Bold Converter
# ══════════════════════════════════════════════════════════════
def _bold_unicode(text: str) -> str:
    """Convert ASCII letters/digits to Unicode Mathematical Bold."""
    out = []
    for ch in text:
        c = ord(ch)
        if 0x41 <= c <= 0x5A:      # A-Z
            out.append(chr(0x1D5D4 + c - 0x41))
        elif 0x61 <= c <= 0x7A:    # a-z
            out.append(chr(0x1D5EE + c - 0x61))
        elif 0x30 <= c <= 0x39:    # 0-9
            out.append(chr(0x1D7EC + c - 0x30))
        else:
            out.append(ch)
    return "".join(out)


# ══════════════════════════════════════════════════════════════
#  Apply Premium Emojis
# ══════════════════════════════════════════════════════════════
def apply_premium_emojis(text):
    if not text:
        return text
    # Strip any existing tg-emoji tags to avoid duplication
    clean_text = re.sub(r'<tg-emoji[^>]*>(.*?)</tg-emoji>', r'\1', text)
    result = clean_text

    for emoji, doc_id in PREMIUM_EMOJI_IDS.items():
        if emoji in result:
            result = result.replace(
                emoji,
                f'<tg-emoji emoji-id="{doc_id}">{emoji}</tg-emoji>'
            )
    return result


# ══════════════════════════════════════════════════════════════
#  Format Bot Message (main card result formatter)
# ══════════════════════════════════════════════════════════════
def format_bot_message(title, sections, footer=None):
    """
    Classic single-line format (like before) but with bold Unicode labels.
    Layout:
      💳 CARD ➜ value
      ...
    """
    copyable_fields = ["CARD", "COUNTRY", "BANK", "PROXY", "IP", "BIN", "GATEWAY", "EMAIL", "USER"]

    # Header
    msg = f"<b>{title}</b>\n"
    msg += "━━━━━━━━━━━━━━━━━━━━\n"

    for label, value in sections:
        if label == "SEPARATOR":
            msg += "━━━━━━━━━━━━━━━━━━━━\n"
            continue

        if value is None or str(value).strip() == "":
            continue

        display = str(value)
        if display.lower() in ("unknown", "n/a", "unknown bank", "unknown country", "none", "-"):
            display = "N/A"

        # Extract emoji prefix from label
        emoji_prefix = ""
        clean_label = label
        for emoji in PREMIUM_EMOJI_IDS.keys():
            if emoji in label:
                emoji_prefix = emoji
                clean_label = label.replace(emoji, "").strip()
                break

        # Bold Unicode label
        bold_label = _bold_unicode(clean_label.upper())

        # Build the line
        if any(field in clean_label.upper() for field in copyable_fields):
            msg += f"{emoji_prefix} <b>{bold_label}</b> ➜ <b><code>{display}</code></b>\n"
        else:
            msg += f"{emoji_prefix} <b>{bold_label}</b> ➜ <b>{display}</b>\n"

    if footer:
        msg += "━━━━━━━━━━━━━━━━━━━━\n"
        msg += f"<blockquote><b>{footer}</b></blockquote>\n"

    msg += "━━━━━━━━━━━━━━━━━━━━\n"
    msg += f'🤖 <b>Bot By: <a href="tg://user?id=1296125724">WTF_Ughh</a></b>'

    return apply_premium_emojis(msg)

def progress_bar(pct: float, width: int = 18) -> str:
    """Visual progress bar: ████████░░░░░░░ 62.3%"""
    try:
        pct = max(0.0, min(100.0, float(pct)))
    except Exception:
        pct = 0.0
    filled = int(width * pct / 100)
    return "█" * filled + "░" * (width - filled) + f"  {pct:.1f}%"


# ══════════════════════════════════════════════════════════════
#  Status Style Helper
# ══════════════════════════════════════════════════════════════
def get_status_style(status):
    status = status.upper()
    if "APPROVED" in status or "CHARGED" in status or "SUCCESS" in status:
        return "𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃 ✅"
    elif "DECLINED" in status or "DEAD" in status or "FAILED" in status:
        return "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
    return status