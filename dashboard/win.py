"""Tout ce qui est propre à Windows : mesures, musique, volume, logos, lancement des apps, coffre-fort."""
import sys
if not hasattr(sys, "coinit_flags"): sys.coinit_flags = 0     # COM partagé entre les fils (à régler avant comtypes)
import ctypes, datetime, hashlib, io, json, os, re, socket, subprocess, threading, time
from ctypes import wintypes as W
import comtypes, psutil
from comtypes import GUID, HRESULT, COMMETHOD, POINTER

HIDDEN = subprocess.CREATE_NO_WINDOW
DATA = os.path.join(os.environ["APPDATA"], "ipad-screen")      # réglages et journal, gardés d'une version à l'autre


# ---- Mesures ----
_net, _ifname = {}, [None, None]
def _iface():
    """Carte réseau qui mène à Internet (aucun paquet n'est envoyé)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9)); ip = s.getsockname()[0]
    except OSError: return None
    if _ifname[0] != ip:                         # lent : seulement quand le réseau change
        _ifname[:] = [ip, next((n for n, l in psutil.net_if_addrs().items() if any(a.address == ip for a in l)), None)]
    return _ifname[1]


def _rates():
    name = _iface(); io_ = psutil.net_io_counters(pernic=True).get(name)
    if not io_: return 0, 0
    now, old = time.monotonic(), _net.get(name)
    _net[name] = (now, io_.bytes_recv, io_.bytes_sent)
    if not old or now <= old[0]: return 0, 0
    return tuple(max(0, round((v - o) / (now - old[0]) / 1024)) for v, o in ((io_.bytes_recv, old[1]), (io_.bytes_sent, old[2])))


class _Value(ctypes.Structure): _fields_ = [("status", W.DWORD), ("v", ctypes.c_double)]
class _Item(ctypes.Structure): _fields_ = [("name", W.LPWSTR), ("value", _Value)]
class Counters:
    """Compteurs de performance de Windows : GPU (toutes marques) et zones thermiques, sans droits administrateur."""
    PATHS = {"gpu": r"\GPU Engine(*)\Utilization Percentage", "temp": r"\Thermal Zone Information(*)\High Precision Temperature"}

    def __init__(self):
        self.dll, self.q, self.c = ctypes.WinDLL("pdh"), W.HANDLE(), {}
        self.dll.PdhOpenQueryW(None, None, ctypes.byref(self.q))
        for k, path in self.PATHS.items():
            c = W.HANDLE()
            if self.dll.PdhAddEnglishCounterW(self.q, path, None, ctypes.byref(c)) == 0: self.c[k] = c

    def values(self, k):
        if k not in self.c: return []
        size, n = W.DWORD(), W.DWORD()
        get = lambda buf: self.dll.PdhGetFormattedCounterArrayW(self.c[k], 0x200, ctypes.byref(size), ctypes.byref(n), buf)
        get(None); buf = ctypes.create_string_buffer(size.value + 4096); size.value += 4096
        if get(buf): return []                       # premier passage : pas encore de mesure
        items = ctypes.cast(buf, ctypes.POINTER(_Item))
        return [(items[i].name, items[i].value.v) for i in range(n.value) if items[i].value.status in (0, 1)]

    def read(self):
        """(GPU en %, température en °C), None si Windows ne les donne pas."""
        self.dll.PdhCollectQueryData(self.q)
        engines = {}
        for name, v in self.values("gpu"):           # un compteur par programme et par moteur : additionner les programmes
            e = name.partition("_luid_")[2]; engines[e] = engines.get(e, 0) + v
        t = [v / 10 - 273.15 for _, v in self.values("temp")]
        t = [v for v in t if 15 < v < 125]
        return round(min(100, max(engines.values())), 1) if engines else None, round(max(t), 1) if t else None


_counters = []
def stats():
    if not _counters: _counters.append(Counters())
    gpu, temp = _counters[0].read()
    m, d = psutil.virtual_memory(), psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
    down, up = _rates()
    h, mn = divmod(int(time.time() - psutil.boot_time()) // 60, 60)
    return {"cpu": psutil.cpu_percent(), "ram_used_mb": m.used >> 20, "ram_total_mb": m.total >> 20, "ram_pct": m.percent,
            "host": socket.gethostname(), "uptime": "%d h %02d" % (h, mn) if h else "%d min" % mn,
            "temp_c": temp, "gpu_pct": gpu,
            "disk_pct": d.percent, "disk_used_gb": round(d.used / 1e9, 1), "disk_total_gb": round(d.total / 1e9, 1),
            "net_down_kbs": down, "net_up_kbs": up, "battery": battery()}


def battery():
    b = psutil.sensors_battery()
    return {"pct": round(b.percent), "plug": bool(b.power_plugged)} if b else None


def programs():
    """[(nom, % du processeur, Mo)], les plus gourmands d'abord."""
    out = {}
    for p in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
        if not p.pid or not p.info["name"]: continue           # 0 = « processus inactif »
        o = out.setdefault(re.sub(r"\.exe$", "", p.info["name"], flags=re.I), [0, 0]); o[0] += p.info["cpu_percent"] or 0
        if p.info["memory_info"]: o[1] += p.info["memory_info"].rss >> 20
    return sorted(((n, c / (psutil.cpu_count() or 1), mb) for n, (c, mb) in out.items()), key=lambda x: (-round(x[1]), -x[2]))


def secret(service, key):
    import keyring
    return keyring.get_password(service, key) or ""


# ---- Apps du menu Démarrer ----
_apps, _apps_lock = {}, threading.Lock()
def apps(fresh=False):
    """{nom affiché : identifiant}. Une seconde environ : gardé en mémoire."""
    with _apps_lock:
        if fresh or not _apps:
            out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                                  "[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress @(Get-StartApps)"],
                                 capture_output=True, timeout=30, creationflags=HIDDEN).stdout
            _apps.clear(); _apps.update((a["Name"], a["AppID"]) for a in json.loads(out.decode("utf-8", "replace") or "[]"))
        return dict(_apps)


def find_app(name):
    """Identifiant de l'app : nom exact, sinon nom qui commence pareil (sans tenir compte des majuscules)."""
    n = name.strip().lower()
    for fresh in (False, True):                 # app installée depuis le démarrage : relire la liste une fois
        a = {k.lower(): v for k, v in apps(fresh).items()}
        hit = a.get(n) or next((a[k] for k in sorted(a, key=len) if k.startswith(n)), None)
        if n and hit: return hit
    return None


class SIZE(ctypes.Structure): _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]
class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("size", W.DWORD), ("w", ctypes.c_long), ("h", ctypes.c_long), ("planes", W.WORD), ("bits", W.WORD),
                ("comp", W.DWORD), ("img", W.DWORD), ("x", ctypes.c_long), ("y", ctypes.c_long), ("used", W.DWORD), ("imp", W.DWORD)]
class BITMAP(ctypes.Structure):
    _fields_ = [("type", ctypes.c_long), ("w", ctypes.c_long), ("h", ctypes.c_long), ("stride", ctypes.c_long),
                ("planes", W.WORD), ("bits", W.WORD), ("data", ctypes.c_void_p)]
class IShellItemImageFactory(comtypes.IUnknown):
    _iid_ = GUID("{bcc18b79-ba16-442f-80c4-8a59c30c463b}")
    _methods_ = [COMMETHOD([], HRESULT, "GetImage", (["in"], SIZE, "size"), (["in"], ctypes.c_int, "flags"),
                           (["out"], POINTER(W.HBITMAP), "bitmap"))]


def _shell_image(path, px):
    from PIL import Image
    item = POINTER(IShellItemImageFactory)()
    make = ctypes.OleDLL("shell32").SHCreateItemFromParsingName
    make.argtypes = [W.LPCWSTR, ctypes.c_void_p, POINTER(GUID), ctypes.c_void_p]
    make(path, None, ctypes.byref(IShellItemImageFactory._iid_), ctypes.byref(item))
    bmp = item.GetImage(SIZE(px, px), 4)                 # 4 = icône seulement
    gdi, user = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
    gdi.GetObjectW.argtypes = [W.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi.DeleteObject.argtypes = [W.HANDLE]
    gdi.GetDIBits.argtypes = [W.HDC, W.HBITMAP, W.UINT, W.UINT, ctypes.c_void_p, ctypes.c_void_p, W.UINT]
    user.GetDC.restype = W.HDC; user.GetDC.argtypes = [W.HWND]; user.ReleaseDC.argtypes = [W.HWND, W.HDC]
    dc = user.GetDC(None)
    try:
        b = BITMAP(); gdi.GetObjectW(bmp, ctypes.sizeof(b), ctypes.byref(b))
        head = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), b.w, -b.h, 1, 32)
        buf = ctypes.create_string_buffer(b.w * b.h * 4)
        if not gdi.GetDIBits(dc, bmp, 0, b.h, buf, ctypes.byref(head), 0): raise OSError("GetDIBits")
        im = Image.frombuffer("RGBa", (b.w, b.h), buf.raw, "raw", "BGRa", 0, 1).convert("RGBA")
        if not im.getchannel("A").getbbox(): im.putalpha(255)     # vieille icône sans transparence
        return im
    finally: user.ReleaseDC(None, dc); gdi.DeleteObject(bmp)


def icon_png(name, px=72):
    """Logo : chemin d'une image ou d'un programme, ou nom d'une app du menu Démarrer."""
    from PIL import Image
    path = os.path.expandvars(os.path.expanduser(name))
    if os.path.isabs(path) and path.lower().endswith((".png", ".jpg", ".jpeg", ".ico", ".webp", ".bmp")):
        im = Image.open(path).convert("RGBA")
    elif os.path.isabs(path): im = _shell_image(path, 256)
    else:
        app = find_app(name)
        if not app: raise LookupError("app absente du menu Démarrer")
        im = _shell_image("shell:AppsFolder\\" + app, 256)
    box = im.getchannel("A").point(lambda v: 255 * (v > 16)).getbbox()      # certaines icônes ont une grande marge vide
    if box: im = im.crop(box)
    im.thumbnail((px, px), Image.LANCZOS)
    out = Image.new("RGBA", (px, px)); out.paste(im, ((px - im.width) // 2, (px - im.height) // 2))
    b = io.BytesIO(); out.save(b, "PNG"); return b.getvalue()


# ---- Musique (contrôles multimédias de Windows) ----
_thumb = {}
def _session():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as M
    return M.request_async().get().get_current_session()


def _player(app):
    for name, i in apps().items():
        if i == app: return name
    return os.path.splitext(app.split("!")[0].split("_")[0].split("\\")[-1])[0]


def _read_thumb(ref):
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    s = ref.open_read_async().get()
    try:
        b = Buffer(min(s.size, 8000000))
        return bytes(s.read_async(b, b.capacity, InputStreamOptions.NONE).get())
    finally: s.close()


def now_playing():
    s = _session()
    if not s: return None
    p, t, st = s.try_get_media_properties_async().get(), s.get_timeline_properties(), s.get_playback_info()
    playing = int(st.playback_status) == 4
    if int(st.playback_status) not in (4, 5) or not (p.title or p.artist): return None
    pos, end = t.position.total_seconds(), (t.end_time - t.start_time).total_seconds()
    if playing and end:                          # Windows ne met la position à jour que de temps en temps
        pos += max(0, (datetime.datetime.now(datetime.timezone.utc) - t.last_updated_time).total_seconds())
    art = ""
    try:
        if p.thumbnail:
            data = _read_thumb(p.thumbnail)
            if data: art = "win:" + hashlib.sha1(data).hexdigest(); _thumb.clear(); _thumb[art] = data
    except OSError: pass                         # pochette pas encore prête : au prochain passage
    return {"status": "Playing" if playing else "Paused", "player": _player(s.source_app_user_model_id), "title": p.title,
            "artist": p.artist, "pos": int(min(pos, end)), "len": int(end), "art_url": art}


def thumb(url): return _thumb[url]


def _media(what):
    s = _session()
    if s:
        return {"play": s.try_toggle_play_pause_async, "next": s.try_skip_next_async, "prev": s.try_skip_previous_async}[what]().get()
    key = {"play": 0xB3, "next": 0xB0, "prev": 0xB1}[what]      # rien en cours : touche du clavier
    ctypes.windll.user32.keybd_event(key, 0, 0, 0); ctypes.windll.user32.keybd_event(key, 0, 2, 0)
    return True


def _mics():
    """Micro par défaut, et celui des appels s'il est différent."""
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    found = {}
    for role in (0, 2):
        try: dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(1, role)
        except comtypes.COMError: continue           # aucun micro
        found[dev.GetId()] = dev.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)
    return list(found.values())


def mic():
    m = _mics()
    return {"muted": all(v.GetMute() for v in m)} if m else None


def _speakers():
    """Volume de la sortie audio du moment (AudioUtilities.GetSpeakers relit tout le matériel : 15 fois plus lent)."""
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    dev = AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1)
    return dev.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)


def volume():
    v = _speakers()
    return {"pct": round(v.GetMasterVolumeLevelScalar() * 100), "muted": bool(v.GetMute())}


def _app_sessions(exe):
    from pycaw.pycaw import AudioUtilities
    return [s.SimpleAudioVolume for s in AudioUtilities.GetAllSessions() if s.Process and s.Process.name().lower().startswith(os.path.splitext(exe.lower())[0])]


def app_volume(exe):
    """Volume d'une seule app dans le mélangeur, ou None si elle n'a pas encore fait de son."""
    v = _app_sessions(exe)
    return round(max(s.GetMasterVolume() for s in v) * 100) if v else None


def app_volumes():
    """[(programme, volume, muet)] des apps présentes dans le mélangeur de Windows."""
    from pycaw.pycaw import AudioUtilities
    out = {}
    for s in AudioUtilities.GetAllSessions():
        try: name = s.Process and s.Process.name()
        except psutil.Error: continue
        if name and name not in out: v = s.SimpleAudioVolume; out[name] = (name, round(v.GetMasterVolume() * 100), bool(v.GetMute()))
    return sorted(out.values(), key=lambda v: v[0].lower())


KEYS = {"win": 0x5B, "alt": 0x12, "ctrl": 0x11, "shift": 0x10, "printscreen": 0x2C}
def _press(combo):
    codes = [KEYS.get(k) or (ord(k.upper()) if len(k) == 1 else 0) for k in combo.lower().split("+")]
    if not all(codes): print("touche inconnue :", combo); return False
    for up in (0, 2):
        for c in codes if not up else reversed(codes): ctypes.windll.user32.keybd_event(c, 0, up | (c == 0x5B or c == 0x2C), 0)
    return True


# ---- Capture d'écran ----
def _known_folder(guid):
    p = ctypes.c_wchar_p(); g = GUID(guid)
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)): return os.path.expanduser("~")
    return p.value


CAPTURES = os.path.join(_known_folder("{33E28130-4E1E-4676-835A-98395C3BC3BB}"), "Captures iPad Screen")       # dans Images
def capture():
    """Écran principal dans un PNG. None si l'image est toute noire (jeu en plein écran exclusif)."""
    from PIL import ImageGrab
    im = ImageGrab.grab()
    if not im.convert("L").getbbox(): print("capture noire : mets le jeu en « plein écran fenêtré »"); return None
    os.makedirs(CAPTURES, exist_ok=True)
    path = os.path.join(CAPTURES, time.strftime("%Y-%m-%d %Hh%Mm%S") + ".png"); im.save(path, compress_level=1); return path


# ---- Boutons ----
def _open(target):
    ctypes.windll.user32.AllowSetForegroundWindow(-1)      # laisser l'app passer devant
    folder = os.path.dirname(target) if os.path.isfile(target) else None
    os.startfile(target, cwd=folder or os.path.expanduser("~"))       # beaucoup de jeux cherchent leurs fichiers à côté d'eux


def run(cmd):
    """Une commande de buttons.json, ou une liste de commandes. False si elle n'a pas pu être lancée.
    @app Nom · @open adresse-ou-fichier · @media play|next|prev · @volume [programme.exe] +5|-5|mute · @mic · @capture · @captures (le dossier) · @sound s-2 · @lock · @keys win+alt+r · @discord mute|deaf · sinon commande cmd.exe."""
    if isinstance(cmd, list): return all([run(c) for c in cmd])
    name, _, arg = cmd.partition(" "); arg = arg.strip()
    if name == "@app":
        app = find_app(arg)
        if not app: print("app introuvable dans le menu Démarrer :", arg); return False
        _open("shell:AppsFolder\\" + app)
    elif name == "@open": _open(os.path.expandvars(os.path.expanduser(arg)))
    elif name == "@media": return _media(arg)
    elif name == "@volume":
        exe, _, step = arg.rpartition(" ")
        if exe:                                  # une seule app
            found = _app_sessions(exe)
            for v in found:
                if step == "mute": v.SetMute(not v.GetMute(), None)
                else: v.SetMasterVolume(min(1, max(0, round(v.GetMasterVolume() * 100) + int(step)) / 100), None)
            return bool(found)
        v = _speakers()
        if arg == "mute": v.SetMute(not v.GetMute(), None)
        else: v.SetMasterVolumeLevelScalar(min(1, max(0, round(v.GetMasterVolumeLevelScalar() * 100) + int(arg)) / 100), None)
    elif name == "@mic":                         # pour tout Windows : Discord, jeux, appels
        found = _mics(); cut = not all(v.GetMute() for v in found)
        for v in found: v.SetMute(cut, None)
        return bool(found)
    elif name == "@keys": return _press(arg)
    elif name == "@discord":
        import discord_rpc
        return discord_rpc.toggle(arg)
    elif name == "@sound":
        import sounds
        return sounds.play(arg)
    elif name == "@capture": return bool(capture())
    elif name == "@captures": os.makedirs(CAPTURES, exist_ok=True); _open(CAPTURES)
    elif name == "@lock": return bool(ctypes.windll.user32.LockWorkStation())
    elif name.startswith("@"): print("commande inconnue :", name); return False
    else: subprocess.Popen(cmd, shell=True, creationflags=HIDDEN, cwd=os.path.expanduser("~"),
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
