"""python3 dashboard/test_dashboard.py — vérifie cache, trams et protocole câble (sans réseau ni iPad)."""
import datetime, json, os, socket, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import providers, push_cable as p

# cache : un échec garde la dernière bonne valeur et est retenté
n = [0]
def flaky():
    n[0] += 1
    if n[0] == 2: raise OSError
    return n[0]
assert providers.cached("t", 0.2, flaky) == 1
time.sleep(.25); assert providers.cached("t", 0.2, flaky) == 1
time.sleep(.25); assert providers.cached("t", 0.2, flaky) == 3
assert "error" in providers.cached("t2", 60, lambda: 1 / 0)

# trams : 2 prochains, triés, lignes filtrées, passés exclus
now = datetime.datetime(2026, 1, 1, 8, 0)
providers.CFG["trams"] = {"lines": ["T1", "T4"]}
v = lambda l, h: {"ligne": l, "direction": "X", "heurepassage": "2026-01-01 " + h}
d = providers.next_departures([v("T4", "08:09:00"), v("T1", "08:02:30"), v("C17", "08:01:00"),
                               v("T1", "07:50:00"), v("T1", "08:20:00"), {"ligne": "T1"}], now)
assert [(x["line"], x["min"]) for x in d] == [("T1", 2), ("T4", 9)], d

# protocole : appui -> ack ; id inconnu -> rien ; doublon non renvoyé ; refresh -> tout revient ; EOF détecté
p.ACTIONS.clear(); p.ACTIONS["ok"] = "true"
a, b = socket.socketpair(); b.settimeout(2); f = b.makefile()
l = p.Link(a); threading.Thread(target=l.reader, daemon=True).start()
b.sendall(b'{"cmd":"rm -rf"}\npas du json\n{"cmd":"ok"}\n'); assert json.loads(f.readline()) == {"ack": "ok"}
l.send({"x": 1}); l.send({"x": 1}); l.send({"x": 2})
assert [json.loads(f.readline()) for _ in range(2)] == [{"x": 1}, {"x": 2}]
b.sendall(b'{"cmd":"refresh"}\n'); assert f.readline().startswith("{}),window.__PAGE!=="); assert "buttons" in json.loads(f.readline()); assert "x" not in l.sent
# réglages d'exemple : cartes éteintes, pas d'accès réseau ni trousseau
for c in ("trams", "notion", "gmail", "imap", "quota_cmd"): providers.CFG[c] = None
assert all(g() == providers.OFF for g in (providers.transport, providers.notion, providers.mail, providers.quota))
assert all("cmd" not in m for m in p.MENU)      # l'iPad ne reçoit jamais les commandes
# Cube Hub supprimé : le cube s'éteint, le reste démarre
import importlib, cube
for m in [m for m in sys.modules if m.split(".")[0] == "cubehub"]: del sys.modules[m]
sys.path[:] = [d for d in sys.path if d != cube.ROOT]
providers.CFG["cube_hub"] = "/dossier/absent"; importlib.reload(cube)
assert cube.state() == cube.sprite() == providers.OFF
f.close(); b.close(); assert l.dead.wait(2)
print("OK")
