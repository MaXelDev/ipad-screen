"""python3 dashboard/test_dashboard.py — vérifie cache, trams et protocole câble (sans réseau ni iPad)."""
import datetime, json, os, socket, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()       # jamais les vrais réglages
import cards, layout, providers, push_cable as p
p.settings()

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
assert p.MENU and all("cmd" not in m for m in p.MENU)      # l'iPad ne reçoit jamais les commandes

# mise en page : défaut, fichier abîmé, cartes inconnues, rien de privé vers l'iPad
W = lambda raw, win=True, **cfg: layout.clean(raw, cfg, win)
assert [c["id"] for c in W(None, mode="gaming")["pages"][0]["bottom"]] == ["games", "discord", "claude"] and [c["id"] for c in W(None, False, mode="gaming")["pages"][0]["bottom"]][0] == "trams"
for bad in ([], "x", {"pages": 3}, {"pages": [3]}, {"pages": [], "cards": "x", "theme": 4, "night": []}): assert W(bad)["pages"][0]["top"][0]["id"] == "clock"
raw = {"pages": [{"id": "p", "top": ["clock", "clock", "games", "cpu", "zzz", None, 4], "stats": [{"id": "cpu"}, "j", "memo"], "bottom": [{"id": "memo", "size": 99, "color": "red;"}, {"id": "discord"}, {"id": "c", "color": "#ff0000", "title": "T"}]}],
       "cards": [{"id": "memo", "type": "note", "text": "a"}, {"id": "c", "type": "command", "cmd": "secret", "title": "x"}, {"id": "j", "type": "gauge", "cmd": "secret"}, {"id": "clock", "type": "note"}, {"id": "../x", "type": "note"}, {"id": "k", "type": "?"},
                 {"id": "rac", "type": "launcher", "buttons": [{"id": "z1", "label": "Z", "cmd": "secret"}]}],
       "theme": {"vars": {"--bg": "#010203", "--x": "url(http://x)", "body": "#010203", "--r": "8px", "--card": "rgba(1,2,3,.5)"}, "fx": "?"}, "night": {"on": True, "from": "23:00", "to": "7:00"}}
lay = W(raw); g = lay["pages"][0]
assert [c["id"] for c in g["top"]] == ["clock"] and [c["id"] for c in g["stats"]] == ["cpu", "j"] and g["bottom"][0] == {"id": "memo", "size": 3} and g["bottom"][2] == {"id": "c", "size": 2, "color": "#ff0000", "title": "T"}
assert layout.used(W({"pages": [{"bottom": ["games", "discord", "notion"]}]}, False)) == {"notion"} and "games" not in p.FAST
assert "discord" not in layout.used(W(raw, False)) and set(lay["cards"]) == {"memo", "c", "j", "rac"}
v = layout.view(lay, p.menu); assert "secret" not in json.dumps(v) and v["theme"]["vars"] == {"--bg": "#010203", "--r": "8px", "--card": "rgba(1,2,3,.5)"} and v["night"] is None and p.ACTIONS.pop("z1") == "secret"
assert layout.sources(lay) == {"stats", "weather", "discord"}
# notes : cases cochées sur l'iPad, gardées à part
c = {"id": "memo", "text": "# T\n[ ] pain\n- [x] lait\n- point\n\ntexte"}
done = lambda: [x.get("done") for x in cards.note(c)["lines"]]
assert [x["k"] for x in cards.note(c)["lines"]] == ["head", "todo", "todo", "dot", "text", "text"] and done()[1:3] == [False, True]
assert cards.toggle(c, 1) and cards.toggle(c, 2) and done()[1:3] == [True, False] and cards.toggle(c, 1) and done()[1] is False and not cards.toggle(c, 0)
# agenda : répétitions, exception, déplacement, fuseau, journée entière, évènement en cours
ics = "BEGIN:VCALENDAR\r\nBEGIN:VTIMEZONE\r\nDTSTART:19700101T000000\r\nEND:VTIMEZONE\r\n" + "".join("BEGIN:VEVENT\r\n%s\r\nEND:VEVENT\r\n" % e.replace("|", "\r\n") for e in (
    "UID:a|SUMMARY:Cours\\, TD|DTSTART:20260105T080000|DTEND:20260105T100000|RRULE:FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20260301T000000|EXDATE:20260112T080000|BEGIN:VALARM|SUMMARY:non|END:VALARM",
    "UID:a|SUMMARY:Déplacé|RECURRENCE-ID:20260114T080000|DTSTART:20260115T090000|DTEND:20260115T100000", "SUMMARY:Férié|DTSTART;VALUE=DATE:20260113", "SUMMARY:Annulé|STATUS:CANCELLED|DTSTART:20260113T080000",
    "SUMMARY:Long titre|  plié|DTSTART:20260112T060000|DTEND:20260112T090000", "SUMMARY:Une fois par mois|DTSTART:20251216T100000|RRULE:FREQ=MONTHLY;COUNT=5", "SUMMARY:Fini|DTSTART:20250101T100000|RRULE:FREQ=DAILY;COUNT=3")) + "END:VCALENDAR"
e = cards.events(ics, datetime.datetime(2026, 1, 12, 8, 30))
assert [(x[0].strftime("%d %H"), x[3]) for x in e] == [("12 06", "Long titre plié"), ("13 00", "Férié"), ("15 09", "Déplacé"), ("16 10", "Une fois par mois"), ("19 08", "Cours, TD")], e
assert cards.events("BEGIN:VEVENT\nDTSTART:n'importe quoi\nEND:VEVENT\nDTSTART", datetime.datetime.now()) == []
u = cards._when("", "20260701T120000Z")[0]; assert u == datetime.datetime(2026, 7, 1, 12, tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None)
# flux et commandes
assert cards.feed(b'<rss><channel><title>S</title><item><title>Un &amp; <b>deux</b></title></item></channel></rss>') == ["Un & deux"] and cards.feed(b'<feed xmlns="http://www.w3.org/2005/Atom"><title>S</title><entry><title>A</title></entry></feed>') == ["A"]
assert cards.command({"cmd": "echo bonjour"}) == {"text": "bonjour"} and cards.gauge({"cmd": "echo libre 41,5 Go"}) == {"v": 41.5} and cards.gauge({"cmd": "echo rien"}) == {"v": None}
assert "error" in cards.data({"id": "r", "type": "rss", "url": "file:///etc/passwd"}) and "error" in cards.data({"id": "f", "type": "photo", "path": "/absent"})

# réglages relus en direct ; un fichier abîmé garde les précédents
def write(name, text):
    os.makedirs(providers.DATA, exist_ok=True); f = os.path.join(providers.DATA, name + ".json"); open(f, "w", encoding="utf-8").write(text); n[0] += 1; os.utime(f, (n[0] * 100, n[0] * 100))
assert not p.settings()
write("buttons", '[{"id": "b1", "label": "Un", "kind": "cmd", "icon": "star", "cmd": "@page 2", "pages": ["p"]}]'); assert p.settings() and p.MENU[0]["pages"] == ["p"] and p.ACTIONS["b1"] == "@page 2"
write("layout", json.dumps(raw)); assert p.settings() and p.wanted()[3][0]["id"] == "c" and p.VIEW["pages"][0]["id"] == "p"
write("layout", '{"pages": ['); assert not p.settings() and p.VIEW["pages"][0]["id"] == "p"
write("buttons", '{"a": 1}'); assert not p.settings() and "b1" in p.ACTIONS
# Cube Hub supprimé : le cube s'éteint, le reste démarre
import importlib, cube
for m in [m for m in sys.modules if m.split(".")[0] == "cubehub"]: del sys.modules[m]
sys.path[:] = [d for d in sys.path if d != cube.ROOT]
providers.CFG["cube_hub"] = "/dossier/absent"; importlib.reload(cube)
assert cube.state() == cube.sprite() == providers.OFF
f.close(); b.close(); assert l.dead.wait(2)

# porte du Studio : sans le bon jeton, rien ; avec, il reçoit tout et peut changer de page
threading.Thread(target=p.studio_door, daemon=True).start()
while not os.path.exists(p.STUDIO): time.sleep(.02)
door = json.load(open(p.STUDIO))
def knock(first):
    s = socket.create_connection(("127.0.0.1", door["port"])); s.settimeout(5); s.sendall(first); return s
for first in (b'{"token": "faux"}\n', b"POST / HTTP/1.1\r\n\r\n", b"[]\n", b"x" * 300):
    s = knock(first)
    try: assert s.recv(10) == b""
    except ConnectionError: pass
s = knock(json.dumps({"token": door["token"]}).encode() + b"\n"); f = s.makefile(); first = json.loads(f.readline())
assert first["layout"]["pages"] and "wall" in first and "wall" not in first["layout"]
s.sendall(b'{"cmd":"page-2"}\n'); got = {}
while "page" not in got: got.update(json.loads(f.readline()))
assert got["page"] == "2" and got["engine"]["ipad"] is False
f.close(); s.close()

# carte pas encore réglée : un message utile, pas une erreur
for c in ({"id": "vide", "type": "agenda"}, {"id": "vide", "type": "command"}, {"id": "vide", "type": "photo"}): assert cards.data(c).get("todo"), c["type"]

# assistant du Studio : une réponse JSON par ligne, jamais de secret
def helper(*a): return subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "studio.py"), *a], capture_output=True, text=True, timeout=60)
assert json.loads(helper("secret-state", "absent-xyz").stdout) == {"absent-xyz": False}
assert json.loads(helper("autostart", "state").stdout)["on"] in (True, False) and isinstance(json.loads(helper("apps").stdout), list)
assert helper("rien").returncode == 2 and helper().returncode == 2
print("OK")
