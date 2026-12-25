"""Tout ce qui est propre à Linux (GNOME) : apps installées, logos, volume, commandes « @ » des boutons, programmes ouverts.
Mêmes noms que win.py : le reste du dashboard ne fait pas la différence."""
import configparser, glob, io, os, re, shutil, subprocess, time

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


def windows():
    """[(titre, classe, programme, date de lancement)]. Wayland ne donne pas les fenêtres : on regarde les programmes de l'utilisateur."""
    out, me = [], os.getuid()
    with open("/proc/uptime") as f: boot = time.time() - float(f.read().split()[0])
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            if os.stat("/proc/" + pid).st_uid != me: continue
            exe = os.readlink("/proc/%s/exe" % pid)
            with open("/proc/%s/cmdline" % pid, "rb") as f: args = f.read(20000).decode("utf-8", "replace").split("\0")
            t0 = boot + _stat(pid)[2] / os.sysconf("SC_CLK_TCK")
        except (OSError, ValueError, IndexError): continue
        cls = "GLFW30" if os.path.basename(exe) == "java" and any("net.minecraft." in a or "org.prismlauncher.EntryPoint" in a for a in args) else ""
        if exe.endswith(("/wine64-preloader", "/wine-preloader", "/wine64", "/wine")) and args[0]: exe = args[0].replace("\\", "/")       # jeu Windows : son vrai nom
        out.append(("Minecraft" if cls else os.path.basename(exe), cls, exe, t0))
    return out


def steam_running():
    """Numéro du jeu Steam ouvert, ou 0."""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f: m = re.search(rb"SteamLaunch\0AppId=(\d+)", f.read(4000))
        except OSError: continue
        if m: return int(m[1])
    return 0


def steam_root():
    return next((p for p in (HOME + "/.local/share/Steam", HOME + "/.steam/steam", HOME + "/.var/app/com.valvesoftware.Steam/.local/share/Steam") if os.path.isdir(p + "/steamapps")), None)


# ---- Boutons ----
def pictures(): return _out("xdg-user-dir", "PICTURES") if shutil.which("xdg-user-dir") else HOME


def run(cmd):
    """Une commande de buttons.json, ou une liste. False si elle n'a pas pu être lancée.
    @app Nom · @open adresse-ou-fichier · @media play|next|prev · @volume +5|-5|mute · @mic · @capture · @captures · @lock · sinon commande shell."""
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
        if arg == "mute": return _ok("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle")
        n = int(arg); return _ok("wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", "%d%%%s" % (abs(n), "+" if n > 0 else "-"))
    if name == "@mic": return _ok("wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle")
    if name == "@capture":                                   # portail de GNOME : silencieux, dans le dossier Images
        return _ok("gdbus", "call", "--session", "--dest", "org.freedesktop.portal.Desktop", "--object-path", "/org/freedesktop/portal/desktop",
                   "--method", "org.freedesktop.portal.Screenshot.Screenshot", "", "{'interactive': <false>}")
    if name == "@captures": return go("xdg-open", pictures())
    if name == "@lock": return _ok("loginctl", "lock-session")
    if name.startswith("@"): print("commande absente sous Linux :", name); return False
    subprocess.Popen(cmd, shell=True, start_new_session=True, **QUIET); return True
