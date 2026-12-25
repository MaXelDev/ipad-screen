#!/usr/bin/env python3
"""Pont PC <-> app iPadScreen par le CÂBLE (bidirectionnel, une ligne = un objet JSON).
PC -> iPad : données du dashboard, envoyées seulement quand elles changent, + {"ack":"<id>"} après un appui.
iPad -> PC : appuis {"cmd":"<id>"} -> commande de la LISTE BLANCHE buttons.json (jamais arbitraire) ;
             {"cmd":"refresh"} -> tout renvoyer (page rechargée).
Le PC est client TCP (via iproxy, ou usbmux.py sous Windows) ; l'app écoute.
L'app de réglages (Studio) se branche sur un port local, avec un jeton, et reçoit la même chose que l'iPad.
Les réglages sont relus dès qu'un fichier change : rien à relancer."""
import base64, colorsys, hmac, importlib, io, json, os, queue, re, secrets, signal, socket, subprocess, sys, threading, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_embedded, cards, claude_usage, cube, discord_rpc, layout, providers, server, sounds  # server.stats() lit /proc ; providers pour le reste
WIN, system = providers.WIN, providers.system
if WIN: import games, usbmux, win
voice = games if WIN else system                          # Discord sans configuration : ouvert, en vocal, volume

PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 5902
SCREEN = "exec python3 '%s' >>\"$HOME/.cache/ipadscreen.log\" 2>&1" % os.path.join(HERE, "..", "pc-pipeline", "second_screen.py")
STUDIO = os.path.join(providers.DATA, "studio.json")      # port et jeton du Studio, lisible par l'utilisateur seulement

ACTIONS = {}                       # liste blanche id -> commande : rien d'autre ne peut être lancé
MENU, LAYOUT, VIEW = [], {}, {}    # boutons, mise en page complète, et ce que l'iPad en voit

_icons = {}
def icon_uri(name):
    """Logo d'app : chemin d'une image, ou nom d'une app installée (ex. firefox) -> data-URI PNG 72 px."""
    if not name: return ""
    if name not in _icons:
        try: _icons[name] = "data:image/png;base64," + base64.b64encode(system.icon_png(name)).decode()
        except Exception as e: print("icône illisible :", name, type(e).__name__); _icons[name] = ""
    return _icons[name]


def menu(buttons):
    """Ce que voit l'iPad : jamais les commandes. Logo pour une app, nom de pictogramme (app.js) pour une commande."""
    out = []
    for b in buttons:
        if not isinstance(b, dict) or not b.get("id") or not b.get("cmd"): continue
        i, kind = str(b["id"]), b.get("kind") or "cmd"; ACTIONS[i] = b["cmd"]
        m = {"id": i, "label": str(b.get("label") or ""), "kind": kind, "icon": icon_uri(b.get("icon")) if kind == "app" else b.get("icon") or ""}
        if b["cmd"] == "@mic": m["mic"] = True             # tuile rouge quand le micro est coupé
        if isinstance(b.get("pages"), list) and b["pages"]: m["pages"] = b["pages"]
        if layout.COLOR.fullmatch(str(b.get("color") or "")): m["color"] = b["color"]
        out.append(m)
    return out


def page_update():
    """Ligne qui remplace la page de l'iPad si elle est ancienne (mise à jour sans SSH).
    L'app exécute applyData(<ligne>) : on referme l'appel, puis on réécrit le document."""
    html, tag = build_embedded.build()
    js = lambda s: json.dumps(s).replace("</", "<\\/")
    return ('{}),window.__PAGE!==%s&&(function(){var n=setTimeout(function(){},0);while(n--){clearTimeout(n);clearInterval(n)}'
            'document.open();document.write(%s);document.close()})(),void(0' % (js(tag), js(html)))


PAGE = page_update()


def _stamp():
    out = []
    for n in ("config", "buttons", "layout"):
        try: out.append(os.stat(os.path.join(providers.DATA, n + ".json")).st_mtime_ns)
        except OSError: out.append(0)
    return out


_loaded = {"stamp": None, "cube": None}
def settings():
    """(Re)lit les réglages s'ils ont changé. Un fichier illisible est ignoré : on garde les anciens."""
    stamp = _stamp()
    if stamp == _loaded["stamp"]: return False
    first, _loaded["stamp"] = _loaded["stamp"] is None, stamp
    try: cfg, buttons, raw = providers.load("config"), providers.load("buttons"), providers.load("layout")
    except ValueError as e: print("réglages illisibles, les précédents restent :", e); return False
    if not isinstance(cfg, dict) or not isinstance(buttons, list): print("réglages inattendus, les précédents restent"); return False
    if cfg != providers.CFG:
        providers.CFG.clear(); providers.CFG.update(cfg); providers._cache.clear()
        if WIN: games.refresh()
        if cfg.get("cube_hub") != _loaded["cube"] and not first: importlib.reload(cube); _sprite.clear()
    _loaded["cube"] = cfg.get("cube_hub")
    for n in [n for n, v in _icons.items() if not v]: del _icons[n]              # app installée depuis : réessayer
    ACTIONS.clear(); cards.ACTIONS.clear(); LAYOUT.update(layout.clean(raw, providers.CFG, WIN))
    MENU[:] = menu(buttons)
    if not WIN and cfg.get("second_screen", True): MENU.append({"id": "screen", "label": "2e écran", "kind": "cmd", "icon": "screen"})     # GNOME seulement
    VIEW.update(layout.view(LAYOUT, menu))
    return True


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
    d = voice.discord()
    if d["open"]: d["rpc"] = discord_rpc.state
    return d


_sprite = {}
def sprite():
    if "v" not in _sprite:
        try: _sprite["v"] = cube.sprite()
        except Exception as e: _sprite["v"] = None; print("images de Cube Hub illisibles :", type(e).__name__)
    return _sprite["v"]


# nom -> mesure. Rapides : à chaque passage ; lentes : chacune dans son fil. Seules celles de la mise en page sont lues.
FAST = {"stats": server.stats, "now_playing": now_playing, "volume": system.volume, "cube": cube.state, "mic": system.mic, "discord": discord, "sounds": sounds.state}
if WIN: FAST.update(playing=games.playing, games=games.library)
SLOW = {"weather": providers.weather, "transport": providers.transport, "notion": providers.notion, "mail": providers.mail, "ping": server.ping,
        "quota": lambda: providers.quota() if providers.CFG.get("quota_cmd") else claude_usage.usage()}


def wanted():
    """Données utiles à la mise en page du moment : (rapides, lentes, cartes rapides, cartes lentes)."""
    need, mine = layout.sources(LAYOUT), [c for i, c in LAYOUT["cards"].items() if i in layout.used(LAYOUT)]
    if any("mic" in m for m in MENU + [b for c in VIEW["cards"] for b in c.get("buttons", [])]): need.add("mic")
    return [k for k in FAST if k in need], [k for k in SLOW if k in need], [c for c in mine if c["type"] in cards.FAST], [c for c in mine if c["type"] in cards.SOURCES]


def fast():
    out, (names, _, mine, _) = {}, wanted()
    for k, fn in [(k, FAST[k]) for k in names] + [("x-" + c["id"], lambda c=c: cards.FAST[c["type"]](c)) for c in mine]:
        try: out[k] = fn()
        except Exception as e: print(k, ":", type(e).__name__); out[k] = None
    if "now_playing" in out:
        np = out["now_playing"]; out["art"] = artwork(np)
        if np: del np["art_url"]
    return out


LINKS, LATEST, IPAD = [], {}, {"on": False, "why": "recherche de l'iPad"}
WAKE, ACTIVE = threading.Event(), threading.Event()       # rafraîchir maintenant ; quelqu'un regarde


def publish(data):
    LATEST.update(data)
    for l in list(LINKS): l.send(data)


def ipad_is(on, why=""):
    IPAD.update(on=on, why=why)
    for l in list(LINKS):
        if l.studio: l.send({"engine": {"ipad": on, "why": why, "win": WIN}})


_jobs, _alive, _guard, _poke = {}, set(), threading.Lock(), [threading.Event()]
def workers():
    """Un fil par source lente de la mise en page ; il s'arrête quand elle n'y est plus."""
    _, names, _, mine = wanted()
    new = {k: SLOW[k] for k in names}; new.update({"x-" + c["id"]: (lambda c=c: cards.data(c)) for c in mine})
    def loop(k):                    # séparés : un mail lent ne fige pas l'horloge système ni la lecture
        while True:
            ACTIVE.wait(); poke = _poke[0]
            with _guard:
                fn = _jobs.get(k)
                if not fn: _alive.discard(k); return
            publish({k: fn()}); poke.wait(5)
    with _guard:
        _jobs.clear(); _jobs.update(new); todo = set(new) - _alive; _alive.update(todo)
    for k in todo: threading.Thread(target=loop, args=(k,), daemon=True).start()
    old, _poke[0] = _poke[0], threading.Event(); old.set()          # une carte modifiée se met à jour tout de suite


def look():
    """Tout ce qui ne dépend que des réglages. Le fond d'écran est à part : il est lourd et change rarement."""
    return {"layout": {k: v for k, v in VIEW.items() if k != "wall"}, "wall": VIEW["wall"], "buttons": list(MENU), "cube_sprite": sprite() if "claude" in layout.used(LAYOUT) else None}


def refresh_settings():
    if settings():
        workers(); new = look()
        for l in list(LINKS): l.send(new)


class Link:
    """Une connexion à l'app : n'envoie que ce qui a changé."""
    def __init__(self, sock, studio=False):
        self.sock, self.sent, self.studio = sock, {}, studio
        self.lock, self.dead, self.out = threading.Lock(), threading.Event(), queue.Queue(300)
        threading.Thread(target=self.writer, daemon=True).start()

    def writer(self):               # chacun sa file : un iPad en veille ne bloque pas le Studio
        while not self.dead.is_set():
            try: self.sock.sendall(self.out.get(timeout=5))
            except queue.Empty: pass
            except OSError: self.dead.set()

    def put(self, line):
        try: self.out.put_nowait((line + "\n").encode())
        except queue.Full: self.dead.set()

    def send(self, data, force=False):
        with self.lock:
            new = {k: v for k, v in data.items() if force or k not in self.sent or self.sent[k] != v}
            if not new: return
            self.put(json.dumps(new))
            if not force: self.sent.update(new)

    def raw(self, line):
        with self.lock: self.put(line)

    def hello(self):
        if not self.studio: self.raw(PAGE)
        self.send(look())
        self.send(dict(LATEST))

    def handle(self, aid):
        if aid == "refresh":
            with self.lock: self.sent.clear()
            self.hello(); WAKE.set(); return
        if self.studio and aid == "reload": WAKE.set(); return
        box = re.fullmatch(r"k-([a-z0-9-]+)-(\d+)", aid)     # case d'une note
        if box and box[1] in LAYOUT["cards"]:
            if cards.toggle(LAYOUT["cards"][box[1]], int(box[2])): self.send({"ack": aid}, force=True); WAKE.set()
            return
        cmd = SCREEN if aid == "screen" and not WIN else ACTIONS.get(aid) or cards.ACTIONS.get(aid) or voice.ACTIONS_DISCORD.get(aid) or (
            "@sound " + aid if aid.startswith("s-") else WIN and games.ACTIONS.get(aid))   # « screen » : l'app passe en 2e écran, lancer l'émetteur
        if self.studio and re.fullmatch(r"page-\d", aid): cmd = "@page " + aid[5:]
        if not cmd:
            print("appui ignoré (inconnu)"); return
        print("appui ->", aid)
        try:
            if isinstance(cmd, str) and cmd.startswith("@page "):
                for l in list(LINKS): l.send({"page": cmd[6:].strip()}, force=True)
            elif not system.run(cmd): return
        except Exception as e:
            print("échec lancement", aid, ":", e); return
        if WIN and aid in games.ACTIONS: games.tapped(aid)
        self.send({"ack": aid}, force=True)
        threading.Timer(0.25, WAKE.set).start()   # le lecteur/volume a changé : rafraîchir tout de suite

    def reader(self):
        buf = b""
        while True:
            try: d = self.sock.recv(4096)
            except OSError: d = b""
            if not d or len(buf) > 65536:
                self.dead.set(); return
            buf += d
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try: msg = json.loads(line)
                except ValueError: continue
                if isinstance(msg, dict) and "cmd" in msg: self.handle(str(msg["cmd"]))

    def run(self):
        threading.Thread(target=self.reader, daemon=True).start()
        if self.dead.wait(0.5): return False       # iproxy accepte même si l'app est fermée
        print("Studio connecté" if self.studio else "connecté à l'app")
        self.hello(); LINKS.append(self); ACTIVE.set(); WAKE.set()
        if not self.studio: ipad_is(True)
        else: self.send({"engine": {"ipad": IPAD["on"], "why": IPAD["why"], "win": WIN}})
        self.dead.wait(); LINKS.remove(self)
        if not LINKS: ACTIVE.clear(); LATEST.clear()          # plus personne : ne rien garder de périmé
        return True


def shot(*_):
    """kill -USR1 <pid> : l'app enregistre une capture, à lire par `afcclient get ipadscreen-shot.png`."""
    js = "{}),(function(){var f=document.createElement('iframe');f.src='ipadscreen://shot';document.body.appendChild(f)})(),void(0"
    for l in [l for l in LINKS if not l.studio]: threading.Thread(target=l.raw, args=(js,), daemon=True).start()


def studio_door():
    """Port local pour l'app de réglages. La première ligne doit porter le jeton : une page web ne peut donc rien envoyer ici."""
    token, srv = secrets.token_hex(24), socket.create_server(("127.0.0.1", 0))
    os.makedirs(providers.DATA, exist_ok=True)
    fd = os.open(STUDIO + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with open(fd, "w") as f: json.dump({"port": srv.getsockname()[1], "token": token, "pid": os.getpid()}, f)
    os.replace(STUDIO + ".tmp", STUDIO)
    def client(c):
        with c:
            try:
                c.settimeout(5); line = b""
                while not line.endswith(b"\n") and len(line) < 200:
                    d = c.recv(1)
                    if not d: return
                    line += d
                if not hmac.compare_digest(json.loads(line)["token"], token): return
                c.settimeout(None); Link(c, True).run()
            except (OSError, ValueError, KeyError, TypeError): pass
    while True:
        try: threading.Thread(target=client, args=(srv.accept()[0],), daemon=True).start()
        except OSError: time.sleep(1)


def cable():
    """Liaison avec l'iPad, reprise toute seule."""
    said = None
    while True:
        why = "app fermée sur l'iPad, ou iPad débranché"
        try:
            s = usbmux.connect(PORT) if WIN else socket.create_connection(("127.0.0.1", PORT), timeout=10)
            s.settimeout(None)          # sinon recv() expire à 10 s et le lecteur meurt
            with s:
                if Link(s).run(): print("app déconnectée, nouvelle tentative…"); said = None
        except OSError as e: why = str(e)
        if why != said:
            said = why; ipad_is(False, why)
            if WIN: print("en attente :", why)
        time.sleep(2)


def main():
    sys.stdout.reconfigure(line_buffering=True)
    if not WIN: signal.signal(signal.SIGUSR1, shot)
    settings(); workers()
    if providers.CFG.get("discord_client_id"):
        discord_rpc.start(providers.CFG["discord_client_id"], lambda: providers.secret("discord_client_secret"), providers.CFG.get("secrets_service") or "ipad-screen", WAKE.set)
    sounds.start()
    for f in (cable, studio_door): threading.Thread(target=f, daemon=True).start()
    while True:                         # mesures et relecture des réglages, dans le fil principal
        if not ACTIVE.wait(2): refresh_settings(); continue
        WAKE.clear(); refresh_settings(); publish(fast()); WAKE.wait(2)


if __name__ == "__main__":
    main()
