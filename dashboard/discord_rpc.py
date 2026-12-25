"""Salon vocal Discord : qui est là, qui parle, couper micro et casque. Facultatif.
Passe par l'accès local officiel de Discord (RPC). Il faut une application Discord personnelle :
"discord_client_id" dans config.json et le secret `discord_client_secret` (voir README)."""
import json, os, queue, select, socket, struct, threading, time, urllib.error, urllib.parse, urllib.request, uuid
if os.name == "nt": import ctypes, msvcrt

SCOPES, REDIRECT = ["rpc", "rpc.voice.read", "rpc.voice.write"], "http://localhost"
sounds = []                        # soundboard des serveurs
state = {"status": "off"}          # off, closed (Discord fermé), auth (à accepter dans Discord), refused, ok
_todo, _changed = queue.Queue(), lambda: None


class Closed(Exception): pass


class Pipe:
    """Tuyau local de Discord. Lecture par sondage : sous Windows, une lecture bloquante gèlerait aussi l'écriture."""
    def __init__(self, path=None):
        for p in [path] if path else [r"\\.\pipe\discord-ipc-%d" % n for n in range(10)]:
            try: self.f = open(p, "r+b", buffering=0); break
            except OSError: continue
        else: raise Closed
        self.h = ctypes.c_void_p(msvcrt.get_osfhandle(self.f.fileno()))

    def send(self, op, obj):
        b = json.dumps(obj).encode()
        try: self.f.write(struct.pack("<II", op, len(b)) + b)
        except OSError: raise Closed from None

    def _read(self, n):
        b = b""
        while len(b) < n:
            try: d = self.f.read(n - len(b))
            except OSError: d = b""
            if not d: raise Closed
            b += d
        return b

    def ready(self):
        n = ctypes.c_uint32()
        if not ctypes.windll.kernel32.PeekNamedPipe(self.h, None, 0, None, ctypes.byref(n), None): raise Closed
        return n.value >= 8

    def recv(self):
        """Prochain message, ou None s'il n'y a rien."""
        if not self.ready(): return None
        op, size = struct.unpack("<II", self._read(8)); m = json.loads(self._read(size) or b"{}")
        if op == 2: raise Closed
        if op == 3: self.send(4, m); return None
        return m


class Socket(Pipe):
    """Le même accès sous Linux : une socket, à un autre endroit si Discord vient de Flatpak ou de Snap.
    Seuls les dossiers de Discord lui-même : une autre app isolée pourrait se faire passer pour lui."""
    def __init__(self, path=None):
        run = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid(); ids = ("com.discordapp.Discord", "com.discordapp.DiscordCanary")
        for d in [run, *(run + "/app/" + i for i in ids), *(run + "/.flatpak/" + i + "/xdg-run" for i in ids), run + "/snap.discord"]:
            for p in [path] if path else ["%s/discord-ipc-%d" % (d, n) for n in range(10)]:
                self.f = socket.socket(socket.AF_UNIX); self.f.settimeout(10)
                try: self.f.connect(p); return
                except OSError: self.f.close()
        raise Closed

    def send(self, op, obj):
        b = json.dumps(obj).encode()
        try: self.f.sendall(struct.pack("<II", op, len(b)) + b)
        except OSError: raise Closed from None

    def _read(self, n):
        b = b""
        while len(b) < n:
            try: d = self.f.recv(n - len(b))
            except OSError: d = b""
            if not d: raise Closed
            b += d
        return b

    def ready(self): return bool(select.select([self.f], [], [], 0)[0])


if os.name != "nt": Pipe = Socket


class Session:
    def __init__(self, pipe, client_id, get_secret, save_token, load_token):
        self.p, self.cid, self.secret, self.save, self.load = pipe, client_id, get_secret, save_token, load_token
        self.users, self.channel, self.voice, self.early = {}, None, {}, []

    def ask(self, cmd, args=None, evt=None, timeout=10):
        nonce = str(uuid.uuid4())
        self.p.send(1, {k: v for k, v in (("cmd", cmd), ("args", args or {}), ("evt", evt), ("nonce", nonce)) if v is not None})
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            m = self.p.recv()
            if m is None: time.sleep(.03); continue
            if m.get("nonce") == nonce:
                if m.get("evt") == "ERROR": raise PermissionError(m["data"].get("message", "refus"))
                return m.get("data") or {}
            self.early.append(m)
        raise TimeoutError

    def token(self, **form):
        d = urllib.parse.urlencode(dict(client_id=self.cid, client_secret=self.secret(), **form)).encode()
        r = urllib.request.Request("https://discord.com/api/oauth2/token", d, {"User-Agent": "ipad-screen (local, 1.0)"})
        with urllib.request.urlopen(r, timeout=12) as f: t = json.load(f)
        self.save(t["refresh_token"]); return t["access_token"]

    def login(self):
        self.p.send(0, {"v": 1, "client_id": self.cid})
        end = time.monotonic() + 10
        while not (self.p.recv() or {}).get("evt") == "READY":
            if time.monotonic() > end: raise Closed
            time.sleep(.03)
        tok, old = None, self.load()
        if old:
            try: tok = self.token(grant_type="refresh_token", refresh_token=old)
            except urllib.error.HTTPError: pass            # autorisation retirée ou périmée : redemander
        if not tok:
            set_state(status="auth")
            # sans response_type, Discord réclame un redirect_uri… qu'il refuse par ce chemin
            code = self.ask("AUTHORIZE", {"client_id": self.cid, "scopes": SCOPES, "response_type": "code"}, timeout=120)["code"]
            tok = self.token(grant_type="authorization_code", code=code, redirect_uri=REDIRECT)
        self.ask("AUTHENTICATE", {"access_token": tok})
        self.settings(self.ask("GET_VOICE_SETTINGS"))
        for e in ("VOICE_SETTINGS_UPDATE", "VOICE_CHANNEL_SELECT"): self.ask("SUBSCRIBE", evt=e)
        self.enter()
        global sounds
        try:
            d = self.ask("GET_SOUNDBOARD_SOUNDS"); sounds = d if isinstance(d, list) else d.get("soundboard_sounds", d.get("sounds", []))
        except PermissionError as e: print("Discord, bruitages :", e)

    def settings(self, d): self.voice.update({k: bool(d[k]) for k in ("mute", "deaf") if k in d})

    def user(self, v):
        s = v.get("voice_state", {})
        self.users[v["user"]["id"]] = {"name": v.get("nick") or v["user"].get("global_name") or v["user"].get("username", "?"), "talk": False,
                                       "mute": bool(s.get("mute") or s.get("self_mute")), "deaf": bool(s.get("deaf") or s.get("self_deaf"))}

    def enter(self):
        """Salon vocal actuel : s'abonner à ses événements (et quitter l'ancien)."""
        ev = ("VOICE_STATE_CREATE", "VOICE_STATE_UPDATE", "VOICE_STATE_DELETE", "SPEAKING_START", "SPEAKING_STOP")
        d = self.ask("GET_SELECTED_VOICE_CHANNEL")
        if self.channel and self.channel[0] != d.get("id"):
            for e in ev:
                try: self.ask("UNSUBSCRIBE", {"channel_id": self.channel[0]}, e)
                except PermissionError: pass
        new = d.get("id") and (not self.channel or self.channel[0] != d["id"])
        self.users = {}; self.channel = (d["id"], d.get("name") or "Appel") if d.get("id") else None
        for v in d.get("voice_states", []): self.user(v)
        if new:
            for e in ev: self.ask("SUBSCRIBE", {"channel_id": d["id"]}, e)

    def event(self, m):
        e, d = m.get("evt"), m.get("data") or {}
        if e == "ERROR": print("Discord refuse", m.get("cmd"), ":", d.get("message", ""))
        if e == "VOICE_SETTINGS_UPDATE": self.settings(d)
        elif e == "VOICE_CHANNEL_SELECT": self.enter()
        elif e in ("VOICE_STATE_CREATE", "VOICE_STATE_UPDATE"):
            talk = self.users.get(d["user"]["id"], {}).get("talk", False); self.user(d); self.users[d["user"]["id"]]["talk"] = talk
        elif e == "VOICE_STATE_DELETE": self.users.pop(d["user"]["id"], None)
        elif e in ("SPEAKING_START", "SPEAKING_STOP") and d.get("user_id") in self.users: self.users[d["user_id"]]["talk"] = e == "SPEAKING_START"

    def publish(self):
        set_state(status="ok", channel=self.channel and self.channel[1], users=list(self.users.values())[:8], **self.voice)

    def run(self):
        self.login(); self.publish()
        while True:
            m = self.early.pop(0) if self.early else self.p.recv()
            if m: self.event(m); self.publish(); continue
            try: k = _todo.get(timeout=.08)
            except queue.Empty: continue
            if isinstance(k, tuple): cmd, args = "PLAY_SOUNDBOARD_SOUND", {"guild_id": k[1], "sound_id": k[0]}
            else: cmd, args = "SET_VOICE_SETTINGS", {k: not self.voice.get(k)}; self.settings(args); self.publish()
            self.p.send(1, {"cmd": cmd, "args": args, "nonce": str(uuid.uuid4())})      # sans attendre : Discord oublie parfois de répondre


def check(client_id, secret):
    """Avant d'enregistrer : l'identifiant et le secret sont-ils bons, et l'application est-elle à une personne ? "" si tout va bien."""
    def call(path, form=None, **h):
        r = urllib.request.Request("https://discord.com/api/v10" + path, urllib.parse.urlencode(form).encode() if form else None, {"User-Agent": "ipad-screen (local, 1.0)", **h})
        with urllib.request.urlopen(r, timeout=12) as f: return json.load(f)
    try:
        t = call("/oauth2/token", {"grant_type": "client_credentials", "scope": "identify", "client_id": client_id, "client_secret": secret})
        owner = call("/users/@me", Authorization="Bearer " + t["access_token"])["username"]
    except urllib.error.HTTPError as e: return "Discord refuse cet identifiant ou ce secret (%d)." % e.code if e.code in (400, 401) else ""
    except OSError: return ""                      # pas de réseau : ne pas bloquer
    if owner.startswith("team") and owner[4:].isdigit():
        return "Cette application appartient à une équipe (Team). Discord n'accepte que celles de ton propre compte : crées-en une autre avec « Personal » comme propriétaire."
    return ""


def set_state(**new):
    global state
    if new != state: state = new; _changed()


def toggle(what):
    if state["status"] != "ok" or what not in ("mute", "deaf"): return False
    _todo.put(what); return True


def play(sound, guild):
    """Bruitage pour tout le salon vocal. False si on n'est pas en vocal."""
    if state["status"] != "ok" or not state.get("channel"): return False
    _todo.put((sound, guild)); return True


def start(client_id, get_secret, service, changed):
    """Fil de fond : se reconnecte quand Discord s'ouvre."""
    global _changed
    if os.name == "nt": import keyring
    else: import linux as keyring                      # mêmes fonctions, avec le trousseau de GNOME
    _changed = changed
    def loop():
        while True:
            try: Session(Pipe(), str(client_id), get_secret, lambda t: keyring.set_password(service, "discord_refresh_token", t),
                         lambda: keyring.get_password(service, "discord_refresh_token")).run()
            except Closed: set_state(status="closed")
            except Exception as e:
                print("Discord :", type(e).__name__, e if isinstance(e, (PermissionError, urllib.error.HTTPError)) else ""); set_state(status="refused", why="redirect" if "redirect_uri" in str(e) else "owner" if "invalid_scope" in str(e) else "")
                if not keyring.get_password(service, "discord_refresh_token"): return      # jamais autorisé : ne pas redemander en boucle
                time.sleep(110)
            time.sleep(10)
    set_state(status="closed"); threading.Thread(target=loop, daemon=True).start()
