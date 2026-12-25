#!/usr/bin/env python3
"""Pont PC <-> app iPadScreen par le CÂBLE (bidirectionnel, une ligne = un objet JSON).
PC -> iPad : données du dashboard, envoyées seulement quand elles changent, + {"ack":"<id>"} après un appui.
iPad -> PC : appuis {"cmd":"<id>"} -> commande de la LISTE BLANCHE buttons.json (jamais arbitraire) ;
             {"cmd":"refresh"} -> tout renvoyer (page rechargée).
Le PC est client TCP (via iproxy, ou usbmux.py sous Windows) ; l'app écoute."""
import base64, colorsys, glob, io, json, os, re, signal, socket, subprocess, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_embedded, cube, providers, server  # server.stats() lit /proc ; providers pour le reste
WIN = providers.WIN
GAMING = WIN and providers.CFG.get("mode") == "gaming"
if WIN: import usbmux, win
if GAMING: import claude_usage, discord_rpc, games, sounds

PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 5902
BUTTONS = providers.load("buttons")
ACTIONS = {b["id"]: b["cmd"] for b in BUTTONS}          # liste blanche id -> commande
SCREEN = "exec python3 '%s' >>\"$HOME/.cache/ipadscreen.log\" 2>&1" % os.path.join(HERE, "..", "pc-pipeline", "second_screen.py")


def icon_uri(name):
    """Logo d'app : chemin d'une image, ou nom d'icône installée (ex. firefox) -> data-URI PNG 72 px."""
    if not name: return ""
    if WIN:
        try: return "data:image/png;base64," + base64.b64encode(win.icon_png(name)).decode()
        except Exception as e: print("icône illisible :", name, type(e).__name__); return ""
    path = os.path.expanduser(name)
    if not os.path.isabs(path):
        dirs = ("~/.local/share/icons", "~/.local/share/flatpak/exports/share/icons",
                "/var/lib/flatpak/exports/share/icons", "/usr/share/icons")
        found = [f for d in dirs for f in glob.glob("%s/hicolor/*/apps/%s.*" % (os.path.expanduser(d), glob.escape(name)))]
        size = lambda f: 9999 if "/scalable/" in f else int((re.findall(r"/(\d+)x\d+/", f) or [0])[0])
        path = max(found, key=size, default="")
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        ok, png = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 72, 72, True).save_to_bufferv("png", [], [])
        return "data:image/png;base64," + base64.b64encode(png).decode()
    except Exception as e:
        print("icône illisible :", name, type(e).__name__); return ""


# ce que voit l'iPad : jamais les commandes. Logo pour une app, nom de pictogramme (app.js) pour une commande.
MENU = [{"id": b["id"], "label": b["label"], "kind": b["kind"],
         "icon": icon_uri(b.get("icon")) if b["kind"] == "app" else b.get("icon", "")} for b in BUTTONS]
for m, b in zip(MENU, BUTTONS):
    if b["cmd"] == "@mic": m["mic"] = True               # tuile rouge quand le micro est coupé
if not WIN: MENU.append({"id": "screen", "label": "2e écran", "kind": "cmd", "icon": "screen"})     # 2e écran : GNOME seulement


def page_update():
    """Ligne qui remplace la page de l'iPad si elle est ancienne (mise à jour sans SSH).
    L'app exécute applyData(<ligne>) : on referme l'appel, puis on réécrit le document."""
    html, tag = build_embedded.build()
    js = lambda s: json.dumps(s).replace("</", "<\\/")
    return ('{}),window.__PAGE!==%s&&(function(){var n=setTimeout(function(){},0);while(n--){clearTimeout(n);clearInterval(n)}'
            'document.open();document.write(%s);document.close()})(),void(0' % (js(tag), js(html)))


PAGE = page_update()


def _run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=2).stdout.rstrip("\n")


def now_playing():
    if WIN: return win.now_playing()
    f = _run("playerctl", "metadata", "--format", "\x1f".join(
        ["{{status}}", "{{playerName}}", "{{title}}", "{{artist}}", "{{position}}", "{{mpris:length}}", "{{mpris:artUrl}}"]
    )).split("\x1f")
    if len(f) != 7 or not f[0]:
        return None
    us = lambda v: int(v) // 1000000 if v.isdigit() else 0
    return {"status": f[0], "player": f[1], "title": f[2], "artist": f[3],
            "pos": us(f[4]), "len": us(f[5]), "art_url": f[6]}


def volume():
    if WIN: return win.volume()
    out = _run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
    m = re.search(r"([\d.]+)", out)
    return {"pct": round(float(m.group(1)) * 100), "muted": "MUTED" in out} if m else None


def accent(im):
    """Couleur vive la plus présente (la moyenne donne toujours un gris-brun terne)."""
    best, score = (0.5, 0.0, 0.5), -1
    for n, (r, g, b) in im.resize((48, 48)).quantize(12).convert("RGB").getcolors():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if n * s * s * v > score: best, score = (h, s, v), n * s * s * v
    h, s, v = best
    return "%d,%d,%d" % tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, min(s, .75), min(max(v, .55), .8)))


_art = {"key": None, "val": None}
def artwork(np):
    """Pochette en vignette + couleur dominante. Recalculée seulement au changement de morceau."""
    key = (np["art_url"], np["title"]) if np and np["art_url"].startswith(("file://", "http://", "https://", "win:")) else None
    if key != _art["key"]:
        _art.update(key=key, val=None)
        if key:
            try:
                from PIL import Image
                if key[0].startswith("win:"): data = win.thumb(key[0])
                else:
                    with urllib.request.urlopen(key[0], timeout=4) as r: data = r.read(8000000)
                im = Image.open(io.BytesIO(data)).convert("RGB")
                box = im.convert("L").point(lambda v: 255 * (v > 28)).getbbox()   # bandes noires des vidéos
                if box and box[2] - box[0] > im.width // 2 and box[3] - box[1] > im.height // 2: im = im.crop(box)
                w, h = im.size; c = min(w, h)
                im = im.crop(((w - c) // 2, (h - c) // 2, (w + c) // 2, (h + c) // 2)).resize((190, 190))
                b = io.BytesIO(); im.save(b, "JPEG", quality=82)
                _art["val"] = {"uri": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode(),
                               "rgb": accent(im)}
            except Exception as e:
                print("pochette illisible :", type(e).__name__)
    return _art["val"]


def discord():
    d = games.discord()
    if d["open"]: d["rpc"] = discord_rpc.state
    return d


FAST = [("stats", server.stats), ("now_playing", now_playing), ("volume", volume), ("cube", cube.state)]
if any("mic" in m for m in MENU): FAST.append(("mic", win.mic))
if GAMING: FAST += [("playing", games.playing), ("games", games.library), ("discord", discord), ("sounds", sounds.state)]


def fast():
    out = {}
    for k, fn in FAST:
        try:
            out[k] = fn()
        except Exception as e:
            print(k, ":", type(e).__name__); out[k] = None
    np = out["now_playing"]
    out["art"] = artwork(np)
    if np: del np["art_url"]
    return out


# providers.cached() décide quand interroger vraiment le réseau : on peut demander souvent.
SLOW = {"weather": providers.weather, "transport": providers.transport, "notion": providers.notion,
        "mail": providers.mail, "quota": providers.quota}
if GAMING: SLOW = {"weather": providers.weather, "quota": providers.quota if providers.CFG.get("quota_cmd") else claude_usage.usage, "ping": win.ping}


try: SPRITE = cube.sprite()
except Exception as e: SPRITE = None; print("images de Cube Hub illisibles :", type(e).__name__)


class Link:
    """Une connexion à l'app : n'envoie que ce qui a changé."""
    def __init__(self, sock):
        self.sock, self.sent = sock, {}
        self.lock, self.dead, self.wake = threading.Lock(), threading.Event(), threading.Event()

    def send(self, data, force=False):
        with self.lock:
            new = {k: v for k, v in data.items() if force or k not in self.sent or self.sent[k] != v}
            if not new: return
            try:
                self.sock.sendall((json.dumps(new) + "\n").encode())
            except OSError:
                self.dead.set(); self.wake.set(); return
            if not force: self.sent.update(new)

    def raw(self, line):
        with self.lock:
            try: self.sock.sendall((line + "\n").encode())
            except OSError: self.dead.set(); self.wake.set()

    def hello(self):
        self.raw(PAGE)
        self.send({"buttons": MENU, "cube_sprite": SPRITE, "mode": "gaming" if GAMING else ""})

    def handle(self, aid):
        if aid == "refresh":
            with self.lock: self.sent.clear()
            self.hello(); self.wake.set(); return
        cmd = SCREEN if aid == "screen" and not WIN else ACTIONS.get(aid) or (GAMING and (games.ACTIONS.get(aid) or games.ACTIONS_DISCORD.get(aid) or (aid.startswith("s-") and "@sound " + aid)))   # l'app passe en 2e écran : lancer l'émetteur
        if not cmd:
            print("appui ignoré (inconnu)"); return
        print("appui ->", aid)
        try:
            if WIN:
                if not win.run(cmd): return
            else: subprocess.Popen(cmd, shell=True, start_new_session=True, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            print("échec lancement", aid, ":", e); return
        if GAMING and aid in games.ACTIONS: games.tapped(aid)
        self.send({"ack": aid}, force=True)
        threading.Timer(0.25, self.wake.set).start()   # le lecteur/volume a changé : rafraîchir tout de suite

    def reader(self):
        buf = b""
        while True:
            try: d = self.sock.recv(4096)
            except OSError: d = b""
            if not d or len(buf) > 65536:
                self.dead.set(); self.wake.set(); return
            buf += d
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try: msg = json.loads(line)
                except ValueError: continue
                if isinstance(msg, dict) and "cmd" in msg: self.handle(str(msg["cmd"]))

    def slow_loop(self):                # séparé : un mail lent ne fige plus l'horloge système ni la lecture
        def one(k, fn):
            while not self.dead.is_set():
                self.send({k: fn()}); self.dead.wait(5)
        for k, fn in SLOW.items():
            threading.Thread(target=one, args=(k, fn), daemon=True).start()

    def run(self):
        threading.Thread(target=self.reader, daemon=True).start()
        if self.dead.wait(0.5): return False       # iproxy accepte même si l'app est fermée
        print("connecté à l'app")
        self.hello(); self.slow_loop()
        while not self.dead.is_set():
            self.wake.clear(); self.send(fast()); self.wake.wait(2)
        return True


LINKS = []
def shot(*_):
    """kill -USR1 <pid> : l'app enregistre une capture, à lire par `afcclient get ipadscreen-shot.png`."""
    js = "{}),(function(){var f=document.createElement('iframe');f.src='ipadscreen://shot';document.body.appendChild(f)})(),void(0"
    if LINKS: threading.Thread(target=LINKS[0].raw, args=(js,), daemon=True).start()


def main():
    sys.stdout.reconfigure(line_buffering=True)
    if not WIN: signal.signal(signal.SIGUSR1, shot)
    if GAMING and providers.CFG.get("discord_client_id"):
        discord_rpc.start(providers.CFG["discord_client_id"], lambda: providers.secret("discord_client_secret"), providers.CFG["secrets_service"],
                          lambda: LINKS and LINKS[0].wake.set())
    if GAMING: sounds.start()
    why = None
    while True:
        try:
            s = usbmux.connect(PORT) if WIN else socket.create_connection(("127.0.0.1", PORT), timeout=10)
            s.settimeout(None)          # sinon recv() expire à 10 s et le lecteur meurt
            with s:
                LINKS[:] = [Link(s)]
                if LINKS[0].run(): print("app déconnectée, nouvelle tentative…")
            why = None
        except OSError as e:
            if WIN and str(e) != why: why = str(e); print("en attente :", why)
        time.sleep(2)


if __name__ == "__main__":
    main()
