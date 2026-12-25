#!/usr/bin/env python3
"""Mesures du PC (stats) et aperçu du dashboard dans un navigateur du PC : http://localhost:8080 (sans boutons)."""
import json, os, sys, time, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import providers
HOST, PORT = "127.0.0.1", 8080       # local seulement : aucune authentification
FILES = {"/index.html": "text/html", "/style.css": "text/css", "/app.js": "application/javascript"}

def read_cpu():
    def snap():
        with open("/proc/stat") as f:
            p = f.readline().split()[1:]
        v = list(map(int, p)); idle = v[3] + v[4]; return sum(v), idle
    t1, i1 = snap(); time.sleep(0.1); t2, i2 = snap()
    dt, di = t2 - t1, i2 - i1
    return round(100.0 * (dt - di) / dt, 1) if dt else 0.0

def read_mem():
    m = {}
    for line in open("/proc/meminfo"):
        k, _, v = line.partition(":"); m[k] = int(v.split()[0])  # kB
    total = m["MemTotal"] / 1024.0
    avail = m.get("MemAvailable", m["MemFree"]) / 1024.0
    used = total - avail
    return round(used), round(total), round(100.0 * used / total, 1)

def read_temp():
    import glob
    best = None
    for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            c = int(open(p).read().strip()) / 1000.0
            if best is None or c > best: best = c
        except Exception: pass
    return round(best, 1) if best is not None else None

def read_uptime():
    s = float(open("/proc/uptime").read().split()[0]); h = int(s // 3600); m = int((s % 3600) // 60)
    return (str(h) + " h " + str(m).zfill(2)) if h else (str(m) + " min")

_net_prev = {}
def net_rate(iface):
    try:
        for line in open("/proc/net/dev"):
            if line.strip().startswith(iface + ":"):
                f = line.split(":")[1].split()
                rx, tx = int(f[0]), int(f[8]); now = time.time()
                p = _net_prev.get(iface)
                _net_prev[iface] = (now, rx, tx)
                if p and now > p[0]:
                    dt = now - p[0]
                    return round((rx - p[1]) / dt / 1024), round((tx - p[2]) / dt / 1024)  # Ko/s
    except Exception: pass
    return 0, 0

def disk_root():
    st = os.statvfs("/")
    tot = st.f_blocks * st.f_frsize; free = st.f_bavail * st.f_frsize
    used = tot - free
    return round(100.0 * used / tot, 1), round(used / 1e9, 1), round(tot / 1e9, 1)

def net_iface():
    try:
        for line in open("/proc/net/route"):
            f = line.split()
            if len(f) > 2 and f[1] == "00000000": return f[0]
    except Exception: pass
    return "n/d"

def battery():
    import glob
    for d in glob.glob("/sys/class/power_supply/BAT*"):
        try: return {"pct": int(open(d + "/capacity").read()), "plug": open(d + "/status").read().strip() != "Discharging"}
        except (OSError, ValueError): pass
    return None

def gpu():
    """Occupation d'une carte AMD, ou None (Intel et NVIDIA ne la donnent pas dans /sys)."""
    import glob
    for p in glob.glob("/sys/class/drm/card*/device/gpu_busy_percent"):
        try: return int(open(p).read())
        except (OSError, ValueError): pass
    return None

def ping():
    """Aller-retour jusqu'à un serveur proche (1.1.1.1), en ms."""
    t = time.perf_counter()
    try: socket.create_connection(("1.1.1.1", 443), timeout=2).close()
    except OSError: return {"ms": None}
    return {"ms": round((time.perf_counter() - t) * 1000)}

def stats():
    if providers.WIN: return providers.system.stats()
    cu, ct, cp = read_mem()
    down, up = net_rate(net_iface())   # un seul appel : le 2e mesurait sur ~0 s et donnait 0
    return {"cpu": read_cpu(), "load": open("/proc/loadavg").read().split()[0],
            "ram_used_mb": cu, "ram_total_mb": ct, "ram_pct": cp,
            "host": socket.gethostname(), "uptime": read_uptime(),
            "temp_c": read_temp(), "net": net_iface(),
            "disk_pct": disk_root()[0], "disk_used_gb": disk_root()[1], "disk_total_gb": disk_root()[2],
            "net_down_kbs": down, "net_up_kbs": up, "battery": battery(), "gpu_pct": gpu()}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _file(self, path):
        if path not in FILES: self.send_error(404); return
        ct = FILES[path]
        with open(os.path.join(HERE, path[1:]), "rb") as f: b = f.read()
        self.send_response(200); self.send_header("Content-Type", ct + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        try:
            if p == "/api/stats": return self._json(stats())
            if p == "/api/transport": return self._json(providers.transport())
            if p == "/api/notion": return self._json(providers.notion())
            if p == "/api/mail": return self._json(providers.mail())
            if p == "/api/quota": return self._json(providers.quota())
            if p == "/api/layout":
                import layout
                return self._json(layout.view(layout.clean(providers.load("layout"), providers.CFG, providers.WIN), lambda b: []))
            if p == "/api/weather": return self._json(providers.weather())
            if p in ("/", ""): p = "/index.html"
            return self._file(p)
        except Exception as e:
            self._json({"error": str(e)}, 500)

if __name__ == "__main__":
    print("Aperçu : http://localhost:%d  (Ctrl-C pour arrêter)" % PORT)
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
