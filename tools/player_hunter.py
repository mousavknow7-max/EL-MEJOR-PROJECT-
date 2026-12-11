
"""player_hunter.py — validate Midasbuy PUBG player IDs efficiently.

Key optimization: ONE login per account → many lookups per session.
The current midas_lookup_player does a full login per ID (destroys pool).
This does one login and reuses the authenticated session 50-100 times.

Setup:
  1. Copy 50-100 accounts from midas.txt into midas_validators.txt
  2. Delete those lines from midas.txt (so bot doesn't double-use them)
  3. Run: python player_hunter.py --mode mutate --target 500

Strategies:
  mutate  — mutations around known-good seeds (highest hit rate)
  bridge  — IDs between adjacent seeds (nearly guaranteed valid)
  seq     — sequential range
  file    — candidates from a file

Output:
  player.txt                    ← appended valid IDs (openid|zoneid)
  player_hunter_progress.json   ← resumable state
"""

import os as _os
_os.chdir(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os as _os
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_os.path.join(_ROOT, "data") if _os.path.isdir(_os.path.join(_ROOT, "data")) else _ROOT)
import argparse
import json
import logging
import os
import random
import re
import sys
import time

from gates.midas.pubg import (
    Midas, get_next_awake_midas_account, _acc_email, _load_sleep,
    _load_accounts, PLAYER_FILE, MIDAS_ACCOUNTS_FILE,
)

log = logging.getLogger("hunter")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")

PROGRESS_FILE = "player_hunter_progress.json"
VALIDATORS_FILE = "midas_validators.txt"


# ── progress ────────────────────────────────────────────────
def _load_progress():
    if not os.path.exists(PROGRESS_FILE):
        return {"tried": [], "valid": []}
    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        d.setdefault("tried", [])
        d.setdefault("valid", [])
        return d
    except Exception:
        return {"tried": [], "valid": []}


def _save_progress(d):
    try:
        tmp = PROGRESS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp, PROGRESS_FILE)
    except Exception as e:
        log.warning(f"save progress: {e}")


def _append_valid(openid, zoneid, name):
    try:
        existing = set()
        if os.path.exists(PLAYER_FILE):
            with open(PLAYER_FILE, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    s = line.strip()
                    if s and not s.startswith("#"):
                        existing.add(s.split("|")[0].strip())
        if openid in existing:
            return
        with open(PLAYER_FILE, "a", encoding="utf-8") as f:
            f.write(f"{openid}|{zoneid}\n")
        log.info(f"  + saved {openid}|{zoneid} ({name})")
    except Exception as e:
        log.warning(f"append player: {e}")


# ── seed / candidate generation ────────────────────────────
def _load_seeds_from_progress():
    p = _load_progress()
    seeds = []
    for v in p.get("valid", []):
        oid = str(v.get("openid") or "")
        if oid.isdigit():
            seeds.append(oid)
    return list(dict.fromkeys(seeds))


def _load_seeds_from_player_txt():
    if not os.path.exists(PLAYER_FILE):
        return []
    seeds = []
    with open(PLAYER_FILE, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = re.split(r"[|/\s]+", s)
            if parts and parts[0].isdigit():
                seeds.append(parts[0])
    return list(dict.fromkeys(seeds))


def gen_bridge(seeds):
    """Fill gaps between adjacent known-good IDs. Highest hit rate."""
    nums = sorted(set(int(s) for s in seeds))
    out = []
    for i in range(len(nums) - 1):
        a, b = nums[i], nums[i + 1]
        if 0 < (b - a) <= 200:
            for n in range(a + 1, b):
                out.append(str(n))
    return out


def gen_mutate(seeds, radius=100, jitter=5000, target=1000):
    """Mutations: ±1..±radius (deterministic) + random ±jitter."""
    nums = sorted(set(int(s) for s in seeds))
    seen = set(nums)
    out = []

    # deterministic ±1..±radius
    for n in nums:
        for d in range(1, radius + 1):
            for sign in (-1, 1):
                v = n + sign * d
                if v > 0 and v not in seen:
                    seen.add(v)
                    out.append(str(v))
                    if len(out) >= target:
                        return out

    # random jitter
    attempts = 0
    while len(out) < target and attempts < target * 20:
        attempts += 1
        n = random.choice(nums)
        v = n + random.randint(-jitter, jitter)
        if v > 0 and v not in seen:
            seen.add(v)
            out.append(str(v))

    return out


def gen_seq(start, end):
    if end < start:
        start, end = end, start
    return [str(n) for n in range(start, end + 1)]


def gen_algo(seeds, count=1000):
    """Algorithmic generation from seed structure.

    Not sequential. Not random. Each candidate = deterministic function of
    a seed, emitted in wave order so no two adjacent candidates are
    sequentially related.

    Waves (interleaved across seeds at each level):
      L0: ±1, ±2, ±3                 (Fibonacci, immediate neighbors)
      L1: ±5, ±8, ±13                (Fibonacci, near)
      L2: last-2 digit permutations  (same cohort)
      L3: ±prime[i]                  (2,3,5,7,11,13,17,19,23,29,31,37,41,43,47)
      L4: ±21, ±34, ±55, ±89         (Fibonacci, far)
      L5: Halton(2) probe of last 2  (mathematical dispersion)
      L6: Halton(3) probe of last 3  (11-digit seeds only)
    """
    from itertools import permutations

    seed_ints = [int(s) for s in seeds if s.isdigit()]
    if not seed_ints:
        return []
    seeds_set = set(str(n) for n in seed_ints)

    def _halton(i, base):
        result, f = 0.0, 1.0 / base
        while i > 0:
            result += f * (i % base)
            i //= base
            f /= base
        return result

    FIB_CLOSE = [1, 2, 3]
    FIB_NEAR  = [5, 8, 13]
    FIB_FAR   = [21, 34, 55, 89]
    PRIMES    = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47]

    def _perm2(seed_s):
        out = []
        if len(seed_s) < 3:
            return out
        prefix, suf = seed_s[:-2], seed_s[-2:]
        for p in set(permutations(suf)):
            ps = "".join(p)
            if ps != suf:
                out.append(prefix + ps)
        return out

    def _halton2(seed_s, n=25):
        prefix = seed_s[:-2]
        out = []
        for i in range(1, n + 1):
            v = int(_halton(i, 2) * 100)
            if 0 <= v < 100 and prefix + f"{v:02d}" != seed_s:
                out.append(prefix + f"{v:02d}")
        return out

    def _halton3(seed_s, n=25):
        if len(seed_s) < 11:
            return []
        prefix = seed_s[:-3]
        out = []
        for i in range(1, n + 1):
            v = int(_halton(i, 3) * 1000)
            if 0 <= v < 1000 and prefix + f"{v:03d}" != seed_s:
                out.append(prefix + f"{v:03d}")
        return out

    # ── build waves ──
    waves = []

    L0 = []
    for s in seed_ints:
        for f in FIB_CLOSE:
            L0 += [(s + f, s), (s - f, s)]
    waves.append(L0)

    L1 = []
    for s in seed_ints:
        for f in FIB_NEAR:
            L1 += [(s + f, s), (s - f, s)]
    waves.append(L1)

    L2 = []
    for ss in seeds_set:
        for cs in _perm2(ss):
            try: L2.append((int(cs), int(ss)))
            except ValueError: pass
    waves.append(L2)

    L3 = []
    for s in seed_ints:
        for p in PRIMES:
            L3 += [(s + p, s), (s - p, s)]
    waves.append(L3)

    L4 = []
    for s in seed_ints:
        for f in FIB_FAR:
            L4 += [(s + f, s), (s - f, s)]
    waves.append(L4)

    L5 = []
    for ss in seeds_set:
        for cs in _halton2(ss):
            try: L5.append((int(cs), int(ss)))
            except ValueError: pass
    waves.append(L5)

    L6 = []
    for ss in seeds_set:
        for cs in _halton3(ss):
            try: L6.append((int(cs), int(ss)))
            except ValueError: pass
    waves.append(L6)

    # ── emit: interleave seeds within each wave ──
    seen = set()
    out = []
    for wave in waves:
        by_seed = {}
        for cand_n, seed_n in wave:
            by_seed.setdefault(seed_n, []).append(cand_n)
        max_k = max((len(v) for v in by_seed.values()), default=0)
        for k in range(max_k):
            for seed_n in sorted(by_seed.keys()):
                lst = by_seed[seed_n]
                if k >= len(lst):
                    continue
                s = str(lst[k])
                if s in seen or s in seeds_set:
                    continue
                if not (10 <= len(s) <= 11) or lst[k] <= 0:
                    continue
                seen.add(s)
                out.append(s)
                if len(out) >= count:
                    return out
    return out


def gen_file(path):
    if not os.path.exists(path):
        log.error(f"file not found: {path}")
        return []
    out = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = re.split(r"[|/\s]+", s)
            if parts and parts[0].isdigit():
                out.append(parts[0])
    return list(dict.fromkeys(out))


# ── session ────────────────────────────────────────────────
class SessionExpired(Exception):
    pass


class ValidatorSession:
    """One login → many lookups."""

    def __init__(self, account, region, proxy, max_lookups=80,
                 refresh_every=25):
        self.account = account
        self.region = region.lower()
        self.proxy = proxy
        self.max_lookups = max_lookups
        self.refresh_every = refresh_every
        self.lookups_done = 0
        self.m = None

    def login(self):
        dummy_player = {
            "openid": "0", "game_openid": "0", "zoneid": "1",
            "server_id": "1", "region": self.region,
        }
        dummy_card = {
            "number": "4242424242424242", "expiry": "12/28", "cvv": "123",
            "first_name": "x", "last_name": "x", "email": "x@x.com",
        }
        try:
            self.m = Midas(self.account, dummy_player, dummy_card, self.proxy)
            if not self.m.step0_create_session(): return False
            if not self.m.step1_login(): return False
            if not self.m.step2_ctoken(): return False
            return True
        except Exception as e:
            log.warning(f"  login error: {str(e)[:100]}")
            return False

    def lookup(self, openid, zoneid="1"):
        if self.m is None:
            raise SessionExpired("no session")

        # Refresh ctoken periodically (cheap, keeps session alive)
        if self.lookups_done > 0 and self.lookups_done % self.refresh_every == 0:
            if not self.m.step2_ctoken():
                raise SessionExpired("ctoken refresh failed")

        # Override player fields before calling getCharac
        self.m.player["openid"]        = openid
        self.m.player["game_openid"]   = openid
        self.m.player["zoneid"]        = zoneid
        self.m.player["server_id"]     = zoneid
        self.m.player["role_id"]       = openid
        self.m.player["pubg_openid"]   = ""
        self.m.player["username"]      = "Player"

        try:
            ok = self.m.step3_getcharac()
        except Exception as e:
            log.warning(f"  getCharac {openid}: {str(e)[:80]}")
            return None

        # JSON errors = CDN rate limit. Try refreshing ctoken once,
        # then abandon session so we don't waste the whole batch.
        streak = getattr(self.m, "_json_fail_streak", 0)
        if not ok and streak >= 1:
            if streak >= 3:
                raise SessionExpired(f"json errors x{streak} (rate limited)")
            # Refresh ctoken once, cheap recovery attempt
            try:
                self.m.step2_ctoken()
                self.m._json_fail_streak = 0
                ok = self.m.step3_getcharac()
            except Exception:
                pass
            if not ok:
                raise SessionExpired("json errors after refresh")
        if not ok:
            return None

        self.lookups_done += 1
        # Reject banned players — Midas returns them in getCharac but blocks
        # them at order-create. Saving them = burnt check later.
        try:
            last_resp = self.m.player.get("_last_getcharac") or {}
            if last_resp.get("is_ban") is True:
                return None
        except Exception:
            pass
        name = self.m.player.get("username") or ""
        if name and name != "Player":
            return name
        return None


# ── account pool ───────────────────────────────────────────
def _load_validators(path):
    """Validator accounts must NOT appear in midas.txt."""
    if not os.path.exists(path):
        return []
    out = []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            s = line.strip()
            if s and ":" in s and not s.startswith("#"):
                out.append(s)
    return out


# ── main loop ──────────────────────────────────────────────
def hunt(candidates, region, validators, proxy=None, delay=1.2,
         max_per_session=80):
    """Run validation. Returns list of (openid, name)."""
    if not validators:
        log.error("no validator accounts in midas_validators.txt")
        return []

    # Skip accounts already sleeping from a previous run
    sleep = _load_sleep()
    now = int(time.time())
    alive = [a for a in validators
             if not (sleep.get(_acc_email(a), {}).get("until", 0) > now)]
    log.info(f"Validators: {len(alive)}/{len(validators)} awake")

    if not alive:
        log.error("all validators are sleeping")
        return []

    progress = _load_progress()
    tried = set(progress["tried"])
    valid_results = []

    # Filter candidates against tried
    fresh = [c for c in candidates if c not in tried]
    log.info(f"Candidates: {len(fresh)}/{len(candidates)} untried")

    if not fresh:
        log.info("nothing new to validate")
        return []

    capacity = len(alive) * max_per_session
    if len(fresh) > capacity:
        log.warning(f"Capacity {capacity} < candidates {len(fresh)}. "
                    f"Truncating to {capacity}.")
        fresh = fresh[:capacity]

    cand_iter = iter(fresh)

    for i, account in enumerate(alive, 1):
        if cand_iter is None:
            break

        # Split email:password
        if ":" not in account:
            continue
        email, password = account.split(":", 1)
        acc_str = f"{email}:{password}"

        sess = ValidatorSession(
            {"email": email.strip(), "password": password.strip()},
            region, proxy, max_lookups=max_per_session,
        )

        if not sess.login():
            log.warning(f"[{i}/{len(alive)}] login failed for {email}, skipping")
            continue

        log.info(f"[{i}/{len(alive)}] logged in: {email}")
        session_valid = 0

        try:
            while sess.lookups_done < max_per_session:
                try:
                    openid = next(cand_iter)
                except StopIteration:
                    break

                tried.add(openid)
                progress["tried"].append(openid)

                name = sess.lookup(openid)
                if name:
                    session_valid += 1
                    valid_results.append((openid, name))
                    progress["valid"].append({
                        "openid": openid, "name": name,
                        "zoneid": "1", "region": region,
                    })
                    _append_valid(openid, "1", name)

                time.sleep(delay)

                # Periodic progress save
                if sess.lookups_done % 10 == 0:
                    _save_progress(progress)

        except SessionExpired as e:
            log.warning(f"[{i}/{len(alive)}] session expired: {e}")
        except KeyboardInterrupt:
            log.warning("interrupted — saving progress")
            _save_progress(progress)
            raise
        finally:
            log.info(f"[{i}/{len(alive)}] done: "
                     f"{session_valid}/{sess.lookups_done} valid from {email}")

    _save_progress(progress)
    return valid_results


# ── CLI ────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["mutate", "bridge", "seq", "file", "algo"],
                    default="algo")
    ap.add_argument("--target", type=int, default=500,
                    help="number of candidates to generate")
    ap.add_argument("--seeds", default=None,
                    help="seeds source: 'progress' | 'player.txt' | file path")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end",   type=int, default=0)
    ap.add_argument("--file",  default="candidates.txt")
    ap.add_argument("--region", default="eg")
    ap.add_argument("--delay",  type=float, default=1.2)
    ap.add_argument("--max-per-session", type=int, default=80)
    ap.add_argument("--proxy", default=None)
    ap.add_argument("--dry-run", action="store_true",
                    help="generate candidates but don't validate")
    args = ap.parse_args()

    # Build candidates
    if args.mode == "seq":
        if not args.start or not args.end:
            log.error("--mode seq requires --start and --end")
            sys.exit(1)
        candidates = gen_seq(args.start, args.end)

    elif args.mode == "file":
        candidates = gen_file(args.file)

    else:
        # mutate or bridge — need seeds
        seeds = []
        src = args.seeds or "progress"
        if src == "progress":
            seeds = _load_seeds_from_progress()
            if not seeds:
                log.warning("no valid seeds in progress, falling back to player.txt")
                seeds = _load_seeds_from_player_txt()
        elif src == "player.txt":
            seeds = _load_seeds_from_player_txt()
        else:
            seeds = gen_file(src)

        if not seeds:
            log.error(f"no seeds found (source: {src})")
            sys.exit(1)

        log.info(f"Seeds: {len(seeds)}")
        log.info(f"  first: {seeds[:3]}")
        log.info(f"  last:  {seeds[-3:]}")

        if args.mode == "bridge":
            candidates = gen_bridge(seeds)
        elif args.mode == "algo":
            candidates = gen_algo(seeds, count=args.target)
        else:
            candidates = gen_mutate(seeds, target=args.target)

    # De-dup + drop already-tried
    progress = _load_progress()
    tried = set(progress["tried"])
    candidates = list(dict.fromkeys(c for c in candidates if c not in tried))

    log.info(f"Generated {len(candidates)} fresh candidates")
    log.info(f"  sample: {candidates[:5]}")

    if args.dry_run:
        with open("candidates_dryrun.txt", "w") as f:
            f.write("\n".join(candidates))
        log.info(f"Dry run → candidates_dryrun.txt")
        return

    if not candidates:
        log.info("nothing to validate")
        return

    # Load validators
    validators = _load_validators(VALIDATORS_FILE)
    if not validators:
        log.error(f"\n❌ {VALIDATORS_FILE} not found or empty.")
        log.error(f"\nSetup:")
        log.error(f"  1. cp {MIDAS_ACCOUNTS_FILE} {VALIDATORS_FILE}")
        log.error(f"  2. Edit {VALIDATORS_FILE} to keep only 50-100 accounts")
        log.error(f"  3. Remove those lines from {MIDAS_ACCOUNTS_FILE}")
        log.error(f"  4. Re-run this script")
        sys.exit(1)

    results = hunt(candidates, args.region, validators,
                   proxy=args.proxy, delay=args.delay,
                   max_per_session=args.max_per_session)

    print(f"\n{'='*60}")
    print(f"VALIDATION COMPLETE")
    print(f"  Tried:  {len(results) and sum(1 for _ in candidates) or 0}")
    print(f"  Valid:  {len(results)}")
    print(f"  → Appended to {PLAYER_FILE}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()