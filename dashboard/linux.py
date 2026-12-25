"""Tout ce qui est propre à Linux (GNOME) : apps installées, logos, volume, commandes « @ » des boutons, programmes ouverts.
Mêmes noms que win.py : le reste du dashboard ne fait pas la différence."""
import configparser, glob, io, json, os, re, shutil, subprocess, time

QUIET = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
HOME = os.path.expanduser("~")


def _out(*cmd): return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.rstrip("\n")
def _ok(*cmd): return subprocess.run(cmd, timeout=8, **QUIET).returncode == 0


# ---- Apps installées ----
def _dirs():
    d = [os.environ.get("XDG_DATA_HOME") or HOME + "/.local/share"] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    return list(dict.fromkeys(d + [HOME + "/.local/share/flatpak/exports/share", "/var/lib/flatpak/exports/share"]))


_apps = {}
def apps(fresh=False):
    """{nom affiché : identifiant du .desktop}"""
    if fresh or not _apps:
        _apps.clear(); seen = set()
        lang = (os.environ.get("LANG") or "").split("_")[0]
        for d in _dirs():
            for f in sorted(glob.glob(d + "/applications/**/*.desktop", recursive=True)):
                i = os.path.relpath(f, d + "/applications").replace("/", "-")
                if i in seen: continue
                seen.add(i); p = configparser.RawConfigParser(strict=False, interpolation=None); p.optionxform = str
                try: p.read(f, encoding="utf-8"); e = p["Desktop Entry"]
                except (configparser.Error, KeyError, UnicodeDecodeError, OSError): continue
                exe = re.match(r'"(/[^"]+)"|(/\S+)', e.get("Exec", ""))
                if exe and not os.path.exists(exe[1] or exe[2]): continue          # raccourci resté après une désinstallation
                if e.get("Type") == "Application" and e.get("NoDisplay") != "true" and e.get("Hidden") != "true" and e.get("Name"):
                    _apps.setdefault(e.get("Name[%s]" % lang) or e["Name"], {"id": i, "file": f, "icon": e.get("Icon", ""), "name": e["Name"]})
    return {n: a["id"] for n, a in _apps.items()}


def find_app(name):
    n = name.strip().lower()
    for fresh in (False, True):
        apps(fresh); a = {k.lower(): v for k, v in _apps.items()}
        hit = a.get(n) or next((v for v in _apps.values() if n in (v["name"].lower(), v["id"].lower(), v["id"][:-8].lower())), None) or next((a[k] for k in sorted(a, key=len) if k.startswith(n)), None)
        if n and hit: return hit
    return None


def icon_png(name, px=72):
    """Logo : chemin d'une image, nom d'une app installée, ou nom d'icône (ex. firefox)."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    path = os.path.expanduser(name)
    if not os.path.isabs(path):
        def search(n):
            if os.path.isabs(n): return n
            found = [f for d in [HOME + "/.icons", *(x + "/icons" for x in _dirs())] for f in glob.glob("%s/hicolor/*/apps/%s.*" % (d, glob.escape(n)))] + glob.glob("/usr/share/pixmaps/%s.*" % glob.escape(n))
            return max(found, key=lambda f: 9999 if "/scalable/" in f else int((re.findall(r"/(\d+)x\d+/", f) or [0])[0]), default="")
        path = search(path)
        if not path: path = search((find_app(name) or {}).get("icon", ""))
        if not path: raise LookupError("icône absente")
    ok, png = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, px, px, True).save_to_bufferv("png", [], [])
    return bytes(png)


# ---- Son ----
def _wp(target):
    out = _out("wpctl", "get-volume", target); m = re.search(r"([\d.]+)", out)
    return {"pct": round(float(m.group(1)) * 100), "muted": "MUTED" in out} if m else None
def volume(): return _wp("@DEFAULT_AUDIO_SINK@")
def mic(): m = _wp("@DEFAULT_AUDIO_SOURCE@"); return {"muted": m["muted"]} if m else None


def _streams(kind):
    """[(app, flux)] de PipeWire. kind : sink-inputs (ce qui joue) ou source-outputs (ce qui écoute le micro)."""
    out = []
    for s in json.loads(_out("pactl", "--format=json", "list", kind) or "[]"):
        p = s.get("properties", {}); name, exe = p.get("application.name", ""), p.get("application.process.binary", "")
        if exe and (not name or name.startswith(("WEBRTC", "Chromium", "ALSA plug-in"))): name = exe          # Discord et les apps Electron ne disent pas leur nom
        if name and name not in ("pw-play", "ffplay"): out.append((name, s))
    return out


def app_volumes():
    """[(app, volume, muet)] de ce qui fait du son en ce moment."""
    out = {}
    for name, s in _streams("sink-inputs"):
        vols = [int(v["value_percent"].rstrip("% ")) for v in s.get("volume", {}).values()]
        if vols: out.setdefault(name, (name, max(vols), bool(s.get("mute"))))
    return sorted(out.values(), key=lambda v: v[0].lower())


def _app_volume(app, step):
    found = [s for name, s in _streams("sink-inputs") if name.lower() == app.lower()]
    for s in found:
        if step == "mute": _ok("pactl", "set-sink-input-mute", str(s["index"]), "toggle"); continue
        now = max(int(v["value_percent"].rstrip("% ")) for v in s["volume"].values())
        _ok("pactl", "set-sink-input-volume", str(s["index"]), "%d%%" % min(max(100, now), max(0, now + int(step))))
    return bool(found)


# ---- Discord, sans configuration ----
ACTIONS_DISCORD = {"dopen": "@app Discord", "dvdown": "@volume Discord -10", "dvup": "@volume Discord +10", "dmute": "@discord mute", "ddeaf": "@discord deaf"}
def _running(name):
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open("/proc/%s/comm" % pid) as f:
                if f.read().strip() == name: return True
        except OSError: continue
    return False


def discord():
    """Ouvert ? En vocal (il écoute le micro) ? Son volume, s'il joue quelque chose."""
    if not _running("Discord"): return {"open": False, "voice": False, "vol": None}
    return {"open": True, "voice": any(n == "Discord" for n, _ in _streams("source-outputs")), "vol": next((v for n, v, _ in app_volumes() if n == "Discord"), None)}


# ---- Trousseau GNOME (mêmes noms que le module keyring de Windows) ----
def get_password(service, key): return _out("secret-tool", "lookup", "service", service, "key", key).strip() or None
def set_password(service, key, value): subprocess.run(["secret-tool", "store", "--label", "iPad Screen " + key, "service", service, "key", key], input=value.encode(), check=True, timeout=60)
def delete_password(service, key): subprocess.run(["secret-tool", "clear", "service", service, "key", key], timeout=30)


# ---- Programmes ouverts ----
def _stat(pid):
    """(nom, temps processeur, date de lancement en tics, mémoire en Mo)"""
    with open("/proc/%s/stat" % pid) as f: s = f.read()
    name = s[s.index("(") + 1:s.rindex(")")]; v = s[s.rindex(")") + 2:].split()
    return name, int(v[11]) + int(v[12]), int(v[19]), int(v[21]) * os.sysconf("SC_PAGE_SIZE") >> 20


_ticks = {"at": 0, "t": {}}
def programs():
    """[(nom, % du processeur, Mo)], les plus gourmands d'abord."""
    now, new, out = time.monotonic(), {}, {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try: name, t, start, mb = _stat(pid)
        except (OSError, ValueError, IndexError): continue
        new[pid, start] = t; o = out.setdefault(name, [0, 0]); o[1] += mb
        if (pid, start) in _ticks["t"]: o[0] += t - _ticks["t"][pid, start]
    span = max(.1, now - _ticks["at"]) * os.sysconf("SC_CLK_TCK") * (os.cpu_count() or 1); _ticks.update(at=now, t=new)
    return sorted(((n, 100 * c / span, mb) for n, (c, mb) in out.items()), key=lambda x: (-round(x[1]), -x[2]))


# ---- Boutons ----
def pictures(): return _out("xdg-user-dir", "PICTURES") if shutil.which("xdg-user-dir") else HOME


def run(cmd):
    """Une commande de buttons.json, ou une liste. False si elle n'a pas pu être lancée.
    @app Nom · @open adresse-ou-fichier · @media play|next|prev · @volume [app] +5|-5|mute · @mic · @capture · @captures · @lock · @sound s-2 · @discord mute|deaf · sinon commande shell."""
    if isinstance(cmd, list): return all([run(c) for c in cmd])
    name, _, arg = cmd.partition(" "); arg = arg.strip()
    go = lambda *c: bool(subprocess.Popen(c, start_new_session=True, cwd=HOME, **QUIET))
    if name == "@app":
        a = find_app(arg)
        if not a: print("app introuvable :", arg); return False
        return go("gio", "launch", a["file"]) if shutil.which("gio") else go("gtk-launch", a["id"])
    if name == "@open": return go("xdg-open", os.path.expandvars(os.path.expanduser(arg)))
    if name == "@media": return _ok("playerctl", {"play": "play-pause", "next": "next", "prev": "previous"}[arg])
    if name == "@volume":
        app, _, step = arg.rpartition(" ")
        if app: return _app_volume(app, step)
        if arg == "mute": return _ok("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
        n = int(arg); return _ok("wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", "%d%%%s" % (abs(n), "+" if n > 0 else "-"))
    if name == "@mic": return _ok("wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle")
    if name == "@capture":                                   # portail de GNOME : silencieux, dans le dossier Images
        return _ok("gdbus", "call", "--session", "--dest", "org.freedesktop.portal.Desktop", "--object-path", "/org/freedesktop/portal/desktop",
                   "--method", "org.freedesktop.portal.Screenshot.Screenshot", "", "{'interactive': <false>}")
    if name == "@sound": import sounds; return sounds.play(arg)
    if name == "@discord": import discord_rpc; return discord_rpc.toggle(arg)
    if name == "@captures": return go("xdg-open", pictures())
    if name == "@lock": return _ok("loginctl", "lock-session")
    if name.startswith("@"): print("commande absente sous Linux :", name); return False
    subprocess.Popen(cmd, shell=True, start_new_session=True, **QUIET); return True
