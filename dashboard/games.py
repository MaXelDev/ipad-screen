"""Jeux installés, jeu en cours, Discord sans configuration (Windows).
Rien n'est injecté dans les jeux : on lit seulement les fenêtres ouvertes (Linux : les programmes), les fichiers de Steam et le registre."""
import base64, glob, io, json, os, re, shlex, time
import art, providers
WIN, system = providers.WIN, providers.system
if WIN:
    import ctypes, psutil, winreg
    from ctypes import wintypes as W
    import win

HISTORY = os.path.join(providers.DATA, "games.json")            # {id: date de la dernière partie}
KNOWN = (("minecraft", "Minecraft", ("SKlauncher", "Minecraft Launcher", "Prism Launcher")), ("minecraft-rust", "Minecraft Rust", ("Horizon Launcher",)), ("roblox", "Roblox", ("Roblox Player", "Sober")))
FOLDERS = re.compile(r"\\(?:steamapps\\common|XboxGames|Epic Games|Ubisoft Game Launcher\\games|Riot Games|GOG Galaxy\\Games|EA Games)\\([^\\]+)\\", re.I)
NOT_GAMES = {"launcher", "riot client", "steamworks shared", "directxredist"}
ACTIONS = {}                                              # id -> commande, complétée par la liste des jeux


def _reg(path, name, default=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k: return winreg.QueryValueEx(k, name)[0]
    except OSError: return default


# ---- Jeux installés ----
def steam_games():
    """[(appid, nom, dernière partie)] de toutes les bibliothèques Steam."""
    root, out = _reg(r"Software\Valve\Steam", "SteamPath") if WIN else system.steam_root(), []
    if not root: return out
    libs = {os.path.normcase(os.path.normpath(root))}
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8") as f:
            libs |= {os.path.normcase(os.path.normpath(p.replace("\\\\", "\\"))) for p in re.findall(r'"path"\s+"([^"]+)"', f.read())}
    except OSError: pass
    for m in (m for l in libs for m in glob.glob(os.path.join(glob.escape(l), "steamapps", "appmanifest_*.acf"))):
        try:
            with open(m, encoding="utf-8") as f: v = dict(re.findall(r'"(appid|name|LastPlayed)"\s+"([^"]*)"', f.read()))
        except OSError: continue
        if v.get("appid") and v.get("name") and v["appid"] != "228980" and not re.match(r"Proton |Steam Linux Runtime", v["name"]): out.append((v["appid"], v["name"], int(v.get("LastPlayed") or 0)))
    return out


_images = {}
def image(path, size):
    """Image recadrée en JPEG (data-URI), gardée en mémoire."""
    if not path: return ""
    if (path, size) not in _images:
        try:
            from PIL import Image, ImageOps
            b = io.BytesIO(); ImageOps.fit(Image.open(path).convert("RGB"), size).save(b, "JPEG", quality=80)
            _images[path, size] = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
        except Exception as e: print("image de jeu illisible :", type(e).__name__); _images[path, size] = ""
    return _images[path, size]


def _logo(name):
    if ("logo", name) not in _images:
        try: _images["logo", name] = "data:image/png;base64," + base64.b64encode(system.icon_png(name, 96)).decode()
        except Exception: _images["logo", name] = ""
    return _images["logo", name]


def _title(path):
    """Titre dessiné du jeu (PNG transparent), sans ses marges."""
    if not path: return ""
    if ("title", path) not in _images:
        try:
            from PIL import Image
            im = Image.open(path).convert("RGBA"); im = im.crop(im.getchannel("A").getbbox()); im.thumbnail((250, 96), Image.LANCZOS)
            b = io.BytesIO(); im.save(b, "PNG"); _images["title", path] = "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()
        except Exception as e: print("logo de jeu illisible :", type(e).__name__); _images["title", path] = ""
    return _images["title", path]


def _history():
    try:
        with open(HISTORY, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}


def slug(name): return "game-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "x")


def when(t, now=None):
    if not t: return ""
    day = lambda s: time.mktime(time.localtime(s)[:3] + (12, 0, 0, 0, 0, -1)) // 86400
    n = int(day(now or time.time()) - day(t))
    return "aujourd'hui" if n < 1 else "hier" if n == 1 else "il y a %d j" % n if n < 60 else "il y a %d mois" % (n // 30)


TOOLS = re.compile(r"unins|redist|crash|setup|install|vc_|dxweb|dotnet|dowser|updater|helper|config|server", re.I)
def scan(folder):
    """Jeux d'un dossier perso (un sous-dossier = un jeu) : [(nom, dossier, programme, pochette)]."""
    out, root = [], os.path.normpath(os.path.expandvars(os.path.expanduser(folder)))
    for d in sorted(os.scandir(root), key=lambda d: d.name) if os.path.isdir(root) else []:
        if not d.is_dir(): continue
        p = glob.escape(d.path)
        kinds = ("*.exe",) if WIN else ("*.x86_64", "*.AppImage", "start*.sh")
        exes = [f for deep in ((), ("*",), ("*", "*")) for k in kinds for f in glob.glob(os.path.join(p, *deep, k)) if not TOOLS.search(os.path.basename(f))]
        if not exes: continue
        letters = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
        same = lambda f: letters(os.path.splitext(os.path.basename(f))[0])[:6] == letters(d.name)[:6]
        exe = max(exes, key=lambda f: (same(f), -f.count(os.sep), os.path.getsize(f)))       # nom proche du dossier, puis le moins enfoui
        art = [f for f in glob.glob(os.path.join(p, "*")) if re.search(r"(cover|poster|folder)\.(jpe?g|png|webp)$", f, re.I)]
        out.append((re.sub(r"[._]+", " ", d.name).strip(), d.path, exe, art[0] if art else ""))
    return out


_list = {"at": -99, "val": [], "full": {}}
def library():
    """Jeux à afficher, le dernier joué d'abord. Relu chaque minute (jeu installé ou supprimé)."""
    if time.monotonic() - _list["at"] < 60: return _list["val"]
    seen, found, start = _history(), {}, system.apps()
    for g in providers.CFG.get("games") or []:            # choix de l'utilisateur
        i = slug(g["name"]); path = os.path.expandvars(os.path.expanduser(g.get("cover") or ""))
        found[i] = {"id": i, "label": g["name"], "cmd": g["cmd"], "cover": path, "logo": g.get("icon", ""), "exe": g.get("exe", "").lower(), "last": 0}
    for i, name, launchers in KNOWN:
        app = next((l for l in launchers if l in start or any(k.startswith(l) for k in start)), None)
        if app: found.setdefault("game-" + i, {"id": "game-" + i, "label": name, "cmd": "@app " + app, "cover": "", "logo": app, "exe": "", "last": 0})
    for name, folder, exe, poster in (g for f in providers.CFG.get("games_folders") or [] for g in scan(f)):
        found.setdefault(slug(name), {"id": slug(name), "label": name, "cmd": "@open " + exe if WIN else shlex.quote(exe), "cover": poster, "logo": exe if WIN else "", "exe": "", "last": 0,
                                      "dir": os.path.normcase(folder) + os.sep})
    for appid, name, last in steam_games():
        found["game-steam-" + appid] = {"id": "game-steam-" + appid, "label": name, "cmd": "@open steam://rungameid/" + appid, "logo": "", "exe": "",
                                        "cover": "", "last": last, "appid": appid}
    first = [art.plain(n) for n in providers.CFG.get("games_first") or []]
    for i, g in found.items():
        g["last"] = max(g["last"], seen.get(i, 0))
        g["art"] = art.find(re.sub("^game-(steam-)?", "", i), g["label"], g.get("appid"), g["logo"])
    ACTIONS.clear(); ACTIONS.update((i, g["cmd"]) for i, g in found.items())
    rank = lambda g: first.index(art.plain(g["label"])) if art.plain(g["label"]) in first else len(first)
    hidden = {art.plain(n) for n in providers.CFG.get("games_hidden") or []}
    order = [g for g in sorted(found.values(), key=lambda g: (rank(g), -g["last"])) if art.plain(g["label"]) not in hidden][:20]
    _list.update(at=time.monotonic(), full=found, val=[_tile(g) for g in order])
    return _list["val"]


def _tile(g):
    """Affiche du jeu ; à défaut, un morceau du fond avec le logo par-dessus."""
    a = g["art"]; poster = g["cover"] or a["affiche"]
    return {"id": g["id"], "label": g["label"], "when": when(g["last"]), "cover": image(poster or a["fond"], (110, 165)),
            "logo": _logo(g["logo"]) if g["logo"] and not poster else "", "sk": g["logo"] == "SKlauncher"}


def refresh(): _list["at"] = -99
art.changed = refresh


# ---- Jeu en cours ----
_exe = {}
def _program(pid):
    """(programme, date de lancement), gardé tant que la fenêtre existe."""
    if pid not in _exe:
        try:
            p = psutil.Process(pid); started = p.create_time()
            try: path = p.exe()
            except psutil.Error: path = p.name()          # certains anti-triches cachent le chemin
            _exe[pid] = (path, started)
        except (psutil.Error, OSError): _exe[pid] = ("", 0)
    return _exe[pid]


def _windows():
    """[(titre, classe, programme, date de lancement)] des fenêtres visibles."""
    u, out, pids = ctypes.windll.user32, [], set()
    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def each(h, _):
        if u.IsWindowVisible(W.HWND(h)):
            t, c, pid = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64), W.DWORD()
            u.GetWindowTextW(W.HWND(h), t, 256)
            if t.value:
                u.GetClassNameW(W.HWND(h), c, 64); u.GetWindowThreadProcessId(W.HWND(h), ctypes.byref(pid))
                pids.add(pid.value); out.append((t.value, c.value, pid.value))
        return True
    u.EnumWindows(each, 0)
    for old in set(_exe) - pids: del _exe[old]
    return [(t, c, *_program(p)) for t, c, p in out]


windows = _windows if WIN else system.windows


def detect(wins, steam_id, full):
    """(id, nom, détail, date de lancement ou 0) du jeu en cours, ou None."""
    for title, cls, exe, t0 in wins:
        base = os.path.basename(exe).lower()
        mine = next((g for g in full.values() if (g["exe"] and g["exe"] == base) or (g.get("dir") and os.path.normcase(exe).startswith(g["dir"]))), None)
        if mine: return mine["id"], mine["label"], "", t0
        if (base in ("java.exe", "javaw.exe") and cls in ("GLFW30", "LWJGL")) or base == "minecraft.windows.exe":
            m = re.match(r"Minecraft\S*\s*(.*)", title)
            return "game-minecraft", "Minecraft", (m.group(1) if m else title).replace("Singleplayer", "Solo").replace("Multiplayer", "Multijoueur"), t0
        if base == "horizon-client.exe": return "game-minecraft-rust", "Minecraft Rust", "", t0
        if base == "robloxplayerbeta.exe": return "game-roblox", "Roblox", "", t0
    if steam_id:
        i = "game-steam-%d" % steam_id
        return i, full[i]["label"] if i in full else "Jeu Steam", "", 0
    for title, cls, exe, t0 in wins:
        m = FOLDERS.search(exe)
        if m and m.group(1).lower() not in NOT_GAMES: return slug(m.group(1)), m.group(1), "", t0
    return None


LAUNCHERS = {"sklauncher.exe": ("game-minecraft", "SKlauncher"), "horizon-launcher.exe": ("game-minecraft-rust", "Horizon")}
def starting(wins, full):
    """Jeu pas encore ouvert : on vient de toucher sa tuile, ou son lanceur est à l'écran."""
    if _now["tap"] and time.monotonic() - _now["tap"][1] < 40 and _now["tap"][0] in full: return _now["tap"][0], "Lancement…"
    for _, _, exe, _ in wins:
        i, name = LAUNCHERS.get(os.path.basename(exe).lower(), ("", ""))
        if i in full: return i, name + " est ouvert"
    return None


def tapped(aid): _now["tap"] = (aid, time.monotonic())


_now = {"id": None, "since": 0, "tap": None}
def playing():
    """Jeu en cours pour l'iPad, ou {"id": None}. Note la partie dans l'historique."""
    library(); wins, full = windows(), _list["full"]
    g = detect(wins, _reg(r"Software\Valve\Steam", "RunningAppID", 0) if WIN else system.steam_running(), full)
    if (g and g[0]) != _now["id"]:
        ended = _now["id"]; _now.update(id=g and g[0], since=(g and g[3]) or time.time(), tap=None)
        h = _history(); h.update({i: int(time.time()) for i in (ended, g and g[0]) if i})
        os.makedirs(providers.DATA, exist_ok=True)
        with open(HISTORY, "w", encoding="utf-8") as f: json.dump(h, f)
        refresh()
    if g: i, name, detail, wait = g[0], g[1], g[2], False
    else:
        s = starting(wins, full)
        if not s: return {"id": None}
        i, detail, wait = s[0], s[1], True; name = full[i]["label"]
    own = full.get(i); a = own["art"] if own else art.find(re.sub("^game-(steam-)?", "", i), name, i[11:] if i.startswith("game-steam-") else None)
    if own and own["label"] != name: name = own["label"]
    return {"id": i, "name": name, "detail": detail, "wait": wait, "min": 0 if wait else int(time.time() - _now["since"]) // 60,
            "hero": image(a["fond"] or a["affiche"], (860, 330)), "title": _title(a["logo"]), "logo": _logo(own["logo"]) if own and own["logo"] and not a["logo"] else ""}


# ---- Discord, sans configuration ----
MIC = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged"
def mic_in_use():
    """Windows note quand un programme ouvre le micro : pour Discord, c'est « en vocal »."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, MIC) as k:
            for n in range(winreg.QueryInfoKey(k)[0]):
                name = winreg.EnumKey(k, n)
                if "#discord#" in name.lower() and _reg(MIC + "\\" + name, "LastUsedTimeStart") and _reg(MIC + "\\" + name, "LastUsedTimeStop") == 0: return True
    except OSError: pass
    return False


def discord():
    is_open = any(p.info["name"] and p.info["name"].lower() == "discord.exe" for p in psutil.process_iter(["name"]))
    vol = win.app_volume("Discord.exe") if is_open else None
    return {"open": is_open, "voice": is_open and mic_in_use(), "vol": vol}


ACTIONS_DISCORD = {"dopen": "@app Discord", "dvdown": "@volume Discord.exe -10", "dvup": "@volume Discord.exe +10",
                   "dmute": "@discord mute", "ddeaf": "@discord deaf"}
