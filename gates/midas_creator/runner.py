"""runner.py — batch-register N accounts into midas.txt.

Usage:
  python -m midas_creator.runner --count 50 --workers 4
"""
import argparse
import time
import threading
from pathlib import Path

from .registrar import Registrar


def _load_proxies(path="proxy.txt"):
    p = Path(path)
    if not p.exists():
        return []
    return [l.strip() for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def register_batch(count, workers=4, country="eg", proxy_file="proxy.txt",
                   out_file="midas.txt"):
    proxies = _load_proxies(proxy_file)
    proxy_lock = threading.Lock()
    out_path = Path(out_file)
    out_lock = threading.Lock()

    success = 0
    failed = 0

    def _pick_proxy():
        with proxy_lock:
            if not proxies:
                return None
            return proxies.pop(0)

    def _worker(worker_id):
        nonlocal success, failed
        while True:
            with out_lock:
                if success + failed >= count:
                    return
            proxy = _pick_proxy()
            if not proxy:
                print(f"[worker-{worker_id}] no proxy left")
                return
            try:
                r = Registrar(proxy_str=proxy, country=country).register()
            except Exception as e:
                print(f"[worker-{worker_id}] crash: {e}")
                r = {"ok": False, "error": str(e)}

            with out_lock:
                if r.get("ok"):
                    success += 1
                    with out_path.open("a", encoding="utf-8") as f:
                        f.write(f"{r['email']}:{r['password']}\n")
                    print(f"[✓] {r['email']}:{r['password']}")
                else:
                    failed += 1
                    print(f"[✗] {r.get('email','?')} — {r.get('error','')}")
                print(f"    progress: {success} ok / {failed} fail")

            time.sleep(2)  # cooldown

    threads = [threading.Thread(target=_worker, args=(i,), daemon=True)
               for i in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    print(f"\nDONE: {success} ok / {failed} failed → {out_file}")
    return success, failed


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--country", default="eg")
    ap.add_argument("--proxy-file", default="proxy.txt")
    ap.add_argument("--out", default="midas.txt")
    args = ap.parse_args()

    register_batch(args.count, args.workers, args.country,
                   args.proxy_file, args.out)