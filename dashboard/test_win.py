"""python dashboard/test_win.py (Windows) : liaison USB avec un faux service d'Apple, commandes et réglages. Sans iPad, sans toucher au son."""
import os, plistlib, socket, struct, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["APPDATA"] = tempfile.mkdtemp()             # jamais les vrais réglages
import providers, push_cable as p, usbmux, win

# faux service : un iPad en USB, un en Wi-Fi ; l'app écoute sur 5902 seulement
srv = socket.create_server(("127.0.0.1", 0)); plugged = [True]
def client(c):
    while True:
        h = c.recv(16)
        if len(h) < 16: return c.close()
        m = plistlib.loads(usbmux._read(c, struct.unpack("<I", h[:4])[0] - 16))
        if m["MessageType"] == "ListDevices":
            r = {"DeviceList": [{"DeviceID": 9, "Properties": {"ConnectionType": "Network"}}] +
                 ([{"DeviceID": 4, "Properties": {"ConnectionType": "USB"}}] if plugged[0] else [])}
        else: r = {"Number": 0 if (m["DeviceID"], socket.ntohs(m["PortNumber"])) == (4, 5902) else 3}
        b = plistlib.dumps(r); b = struct.pack("<IIII", 16 + len(b), 1, 8, 1) + b
        c.sendall(b[:7]); c.sendall(b[7:])             # réponse en morceaux
        if r.get("Number") == 0: c.sendall(b"salut"); return
def serve():
    while True: threading.Thread(target=client, args=(srv.accept()[0],), daemon=True).start()
threading.Thread(target=serve, daemon=True).start()
usbmux._service = lambda: socket.create_connection(srv.getsockname(), timeout=5)
def fails(fn, text):
    try: fn()
    except OSError as e: assert text in str(e), e
    else: raise AssertionError(text)
s = usbmux.connect(5902); assert s.recv(5) == b"salut" and s.gettimeout() is None; s.close()
fails(lambda: usbmux.connect(1), "app fermée")
plugged[0] = False; fails(lambda: usbmux.connect(5902), "aucun iPad")

# réglages : l'exemple Windows par défaut, puis ceux de %APPDATA% (même avec le BOM du Bloc-notes)
assert any(b["cmd"] == "@lock" for b in providers.load("buttons"))
os.makedirs(win.DATA)
with open(os.path.join(win.DATA, "buttons.json"), "w", encoding="utf-8-sig") as f: f.write('[{"id":"é"}]')
assert providers.load("buttons") == [{"id": "é"}]

# commandes : une inconnue ou une app absente échoue (tuile rouge), une liste essaie tout
win._apps.clear(); win._apps.update({"Bloc-notes": "note", "Notion Calendar": "cal", "Notion": "notion"})
win.apps = lambda fresh=False: dict(win._apps)
assert win.find_app("notion") == "notion" and win.find_app("bloc") == "note" and win.find_app("") is None
opened = []; win._open = opened.append
assert win.run("@app Notion") and not win.run("@app Absente") and not win.run("@inconnu") and not win.run(["@app Absente", "@app Notion"])
assert opened == ["shell:AppsFolder\\notion"] * 2
assert all(m["id"] != "screen" for m in p.MENU)         # pas de 2e écran sous Windows
s = win.stats(); assert 0 < s["ram_pct"] < 100 and s["ram_used_mb"] < s["ram_total_mb"]

# jeux : détection à partir des fenêtres (titre, classe, programme, date)
import _winapi, discord_rpc as D, games, json as J, time
full = {"game-steam-10": {"label": "Jeu Dix", "exe": ""}, "game-perso": {"id": "game-perso", "label": "Perso", "exe": "perso.exe"}}
one = lambda *w, steam=0: games.detect([w] if w else [], steam, full)
assert one("Minecraft* 1.21.4 - Singleplayer", "GLFW30", r"C:\j\javaw.exe", 5) == ("game-minecraft", "Minecraft", "1.21.4 - Solo", 5)
assert one("SKlauncher", "SunAwtFrame", r"C:\j\javaw.exe", 5) is None            # le lanceur n'est pas le jeu
assert one("x", "y", r"D:\p\Perso.exe", 1)[0] == "game-perso" and one("x", "y", "RobloxPlayerBeta.exe", 1)[1] == "Roblox"
assert one(steam=10) == ("game-steam-10", "Jeu Dix", "", 0) and one(steam=11)[1] == "Jeu Steam"
assert one("x", "y", r"C:\XboxGames\Halo Infinite\Content\h.exe", 1)[1] == "Halo Infinite"
assert one("x", "y", r"C:\Program Files\Epic Games\Launcher\e.exe", 1) is None and one("YouTube", "Moz", r"C:\firefox.exe", 1) is None
now = time.mktime((2026, 3, 2, 0, 30, 0, 0, 0, -1))
assert [games.when(now - h * 3600, now) for h in (0, 1, 30)] == ["aujourd'hui", "hier", "il y a 2 j"] and games.when(0) == ""

# Discord : faux serveur sur un tuyau Windows (autorisation, salon, parole, micro, fermeture)
name = r"\\.\pipe\ipad-screen-test-%d" % os.getpid(); calls, muted = [], [False]
h = _winapi.CreateNamedPipe(name, _winapi.PIPE_ACCESS_DUPLEX, 0, 1, 65536, 65536, 0, 0)
def say(o, op=1): b = J.dumps(o).encode(); _winapi.WriteFile(h, struct.pack("<II", op, len(b)) + b)
def person(i, n, m=False): return {"user": {"id": i, "username": n}, "nick": n, "voice_state": {"self_mute": m}}
def fake_discord():
    _winapi.ConnectNamedPipe(h); buf = b""
    while True:
        try: buf += _winapi.ReadFile(h, 65536)[0]
        except OSError: return
        while len(buf) >= 8 and len(buf) >= 8 + struct.unpack("<II", buf[:8])[1]:
            op, n = struct.unpack("<II", buf[:8]); m = J.loads(buf[8:8 + n]); buf = buf[8 + n:]
            if op == 0: say({"cmd": "DISPATCH", "evt": "READY"}); continue
            calls.append(m["cmd"]); d = {}
            if m["cmd"] == "AUTHORIZE": assert m["args"]["response_type"] == "code" and "redirect_uri" not in m["args"]; d = {"code": "c"}
            if m["cmd"] == "GET_SELECTED_VOICE_CHANNEL": d = {"id": "7", "name": "Mine", "voice_states": [person("1", "Léa"), person("2", "Tom", True)]}
            if m["cmd"] == "SET_VOICE_SETTINGS":
                if "deaf" in m["args"]: _winapi.CloseHandle(h); return      # Discord se ferme
                muted[0] = m["args"]["mute"]
            if "VOICE_SETTINGS" in m["cmd"]: d = {"mute": muted[0], "deaf": False}
            say({"cmd": m["cmd"], "nonce": m["nonce"], "data": d})
            if m["cmd"] == "SET_VOICE_SETTINGS": say({"evt": "VOICE_STATE_DELETE", "data": person("2", "Tom")})
            if m["cmd"] == "SUBSCRIBE" and m["evt"] == "SPEAKING_STOP": say({"evt": "SPEAKING_START", "data": {"user_id": "1"}})
threading.Thread(target=fake_discord, daemon=True).start()
D.Session.token = lambda self, **f: "jeton-" + f["grant_type"]
ses = D.Session(D.Pipe(name), "1", None, None, lambda: None); err = []
def go():
    try: ses.run()
    except D.Closed: err.append("fermé")
threading.Thread(target=go, daemon=True).start()
def until(test):
    end = time.time() + 5
    while not test():
        assert time.time() < end, D.state
        time.sleep(.02)
until(lambda: D.state.get("users") and D.state["users"][0]["talk"])
assert calls[:2] == ["AUTHORIZE", "AUTHENTICATE"] and D.state["channel"] == "Mine" and [u["mute"] for u in D.state["users"]] == [False, True]
assert win.run("@discord mute"); until(lambda: D.state["mute"] and len(D.state["users"]) == 1)
assert win.run("@discord deaf"); until(lambda: err == ["fermé"])
assert not win.run("@discord autre")
# autorisation refusée : dit pourquoi, et une seule demande
import keyring; keyring.get_password = lambda *a: None; asked = []
class Refused:
    def __init__(self, *a): asked.append(1)
    def run(self): raise PermissionError('Missing "redirect_uri" in request.')
real = D.Session, D.Pipe; D.Session, D.Pipe = Refused, lambda: None
before = threading.active_count(); D.start("1", None, "s", lambda: None); until(lambda: D.state == {"status": "refused", "why": "redirect"})
until(lambda: threading.active_count() <= before); assert asked == [1]; D.Session, D.Pipe = real

# bruitages : sur Discord en vocal, sinon sur le PC ; fichiers perso listés
import sounds as B
played = []; B._play.put = played.append; B.path = lambda i: "son" + i
os.makedirs(B.FOLDER); open(os.path.join(B.FOLDER, "Mon Rire.mp3"), "w").close(); open(os.path.join(B.FOLDER, "note.txt"), "w").close()
D.state = {"status": "ok", "channel": None}; assert B.state()["to"] == "linked" and [x["label"] for x in B.listing()][-1] == "Mon Rire" and len(B.listing()) == 7
assert win.run("@sound s-2") and win.run("@sound s-f-mon-rire-mp3") and not win.run("@sound s-999") and played[0] == "son2" and played[1].endswith("Mon Rire.mp3")
D.state = {"status": "ok", "channel": "Mine"}; assert B.state()["to"] == "all" and B.play("s-2") and D._todo.get_nowait() == ("2", "0") and len(played) == 2

# utilisation de Claude : vraies valeurs seulement, réglages des autres respectés
import claude_usage as U
U.SETTINGS = os.path.join(tempfile.mkdtemp(), "settings.json")
assert U.usage() == {"off": True} and U.keep({}) == {}
U.keep({"rate_limits": {"five_hour": {"used_percentage": 23.5, "resets_at": 5000}}}, 1000); U.keep({"rate_limits": {"seven_day": {"used_percentage": 41.2, "resets_at": 90000}}}, 1000)
u = U.usage(1100); assert (u["session"]["used"], u["semaine"]["used"], u["session"]["seen"]) == (24, 41, "") and u["session"]["reset"]
u = U.usage(6000); assert (u["session"]["used"], u["session"]["reset"], u["semaine"]["used"]) == (0, "", 41) and u["semaine"]["seen"]
def settings(v=None):
    if v is not None: open(U.SETTINGS, "w", encoding="utf-8").write(J.dumps(v))
    return J.load(open(U.SETTINGS, encoding="utf-8"))
settings({"hooks": {"é": 1}}); assert U.install("C:\\p.exe") == "fait" and "claude_usage.py" in settings()["statusLine"]["command"] and settings()["hooks"] == {"é": 1} and U.installed()
U.install("x", False); assert "statusLine" not in settings()
settings({"statusLine": {"command": "autre"}}); U.install("x"); U.install("x", False); assert settings() == {"statusLine": {"command": "autre"}}

# lancement : tuile touchée ou SKlauncher ouvert, puis vrai jeu
full["game-minecraft"] = {"label": "Minecraft", "exe": ""}
assert games.starting([("SKlauncher", "Chrome_WidgetWin_1", r"C:\x\sklauncher.exe", 1)], full) == ("game-minecraft", "SKlauncher est ouvert") and games.starting([], full) is None
full["game-minecraft-rust"] = {"label": "Minecraft Rust", "exe": ""}
assert games.starting([("Horizon Launcher", "x", r"C:\x\horizon-launcher.exe", 1)], full) == ("game-minecraft-rust", "Horizon est ouvert")
assert games.detect([("Horizon", "x", r"C:\x\horizon-client.exe", 9)], 0, full)[:2] == ("game-minecraft-rust", "Minecraft Rust")
games.tapped("game-perso"); assert games.starting([], full) == ("game-perso", "Lancement…")
import art; assert art.plain("Cities: Skylines") == art.plain("Cities Skylines")
# dossier de jeux perso
root = tempfile.mkdtemp()
for f in (r"Mon.Jeu\MonJeu.exe", r"Mon.Jeu\unins000.exe", r"Mon.Jeu\cover.jpg", r"Autre\game\Autre Jeu.exe", r"Vide\x.txt"):
    os.makedirs(os.path.dirname(os.path.join(root, f)), exist_ok=True); open(os.path.join(root, f), "w").close()
assert [(n, os.path.basename(e), os.path.basename(a)) for n, _, e, a in games.scan(root)] == [("Autre", "Autre Jeu.exe", ""), ("Mon Jeu", "MonJeu.exe", "cover.jpg")] and games.scan(root + "x") == []
# liste complète : dossier perso, ordre choisi, image perso
providers.CFG.update(games_folders=[root], games_first=["Mon Jeu"], online_images=False, games=None)
from PIL import Image
os.makedirs(art.MINE); Image.new("RGB", (40, 20), "red").save(os.path.join(art.MINE, "autre-fond.png")); Image.new("RGB", (4, 4)).save(os.path.join(root, "Mon.Jeu", "cover.jpg"))
lib = games.library(); assert lib[0]["label"] == "Mon Jeu" and {g["label"] for g in lib} >= {"Autre", "Mon Jeu"} and games.ACTIONS["game-autre"].endswith("Autre Jeu.exe")
assert next(g for g in lib if g["label"] == "Autre")["cover"].startswith("data:image/jpeg")
games.windows = lambda: [("x", "y", os.path.join(root, "Autre", "game", "Autre Jeu.exe"), time.time() - 125)]
g = games.playing(); assert (g["id"], g["name"], g["min"], g["wait"]) == ("game-autre", "Autre", 2, False) and g["hero"]
games.windows = lambda: []; assert games.playing() == {"id": None} and games._history()["game-autre"]
print("OK")
