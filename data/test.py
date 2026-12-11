import socket
import curl_cffi.requests as r

proxies = [l.strip() for l in open('proxy.txt', encoding='utf-8', errors='ignore') if l.strip()][:3]
print(f"Testing {len(proxies)} proxies...\n")

for p in proxies:
    print('─' * 50)
    print(p[:60])
    parts = p.split(':')
    if len(parts) != 4:
        print('  ❌ not ip:port:user:pass'); continue
    ip, port, u, pw = parts
    try: port_n = int(port)
    except: print('  ❌ bad port'); continue

    # 1) raw TCP
    try:
        s = socket.create_connection((ip, port_n), timeout=5); s.close()
        print('  ✅ TCP connect ok')
    except Exception as e:
        print(f'  ❌ TCP: {type(e).__name__}: {e}'); continue

    # 2) HTTP CONNECT
    try:
        rq = r.get('https://api.ipify.org',
                   proxies={'https': f'http://{u}:{pw}@{ip}:{port}'},
                   timeout=8, impersonate='chrome120')
        print(f'  ✅ HTTP:  {rq.status_code} {rq.text[:20]}')
    except Exception as e:
        print(f'  ❌ HTTP:  {str(e)[:80]}')

    # 3) SOCKS5
    try:
        rq = r.get('https://api.ipify.org',
                   proxies={'https': f'socks5h://{u}:{pw}@{ip}:{port}'},
                   timeout=8, impersonate='chrome120')
        print(f'  ✅ SOCKS5: {rq.status_code} {rq.text[:20]}')
    except Exception as e:
        print(f'  ❌ SOCKS5: {str(e)[:80]}')

print('─' * 50)