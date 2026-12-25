"""Affiches, fonds et logos des jeux. Dans l'ordre : tes images, celles de SKlauncher s'il est installé, celles de Steam.
Tes images : dossier images des réglages (%APPDATA%\\ipad-screen ou ~/.config/ipad-screen), <nom>-affiche, <nom>-fond ou <nom>-logo (.jpg, .png, .webp), par exemple roblox-fond.jpg.
Les images trouvées en ligne restent dans le cache de ce PC ; "online_images": false dans config.json l'interdit."""
import glob, io, json, os, re, struct, threading, urllib.parse, urllib.request
import providers

MINE, CACHE = os.path.join(providers.DATA, "images"), os.path.join(providers.DATA, "cache")
CDN = "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/%s"
FILES = {"affiche": "library_600x900.jpg", "fond": "library_hero.jpg", "logo": "logo.png"}
SAME = {"plutonium": "callofdutyblackopsii"}                  # jeu dont le nom sur Steam est différent
SEARCH = {"plutonium": "Call of Duty Black Ops II"}
ASAR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "sklauncher", "resources", "app.asar")
changed = lambda: None
_asked = set()


def plain(s): return re.sub(r"[^a-z0-9]", "", s.lower())


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ipad-screen"}), timeout=10) as r: return r.read(12000000)


def _save(name, data):
    from PIL import Image
    Image.open(io.BytesIO(data)).verify()
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.join(CACHE, name), "wb") as f: f.write(data)


def _steam_id(name):
    key = plain(name); want = SAME.get(key, key)
    q = urllib.parse.urlencode({"term": SEARCH.get(key, name), "l": "english", "cc": "US"})
    items = json.loads(_get("https://store.steampowered.com/api/storesearch/?" + q)).get("items", [])
    return next((i["id"] for i in items if plain(i["name"]) == want), None)


def _download(slug, name, appid):
    ok = False
    try: appid = appid or _steam_id(name)
    except Exception as e: print("images de", name, ":", type(e).__name__); return
    for kind, f in FILES.items() if appid else ():
        try: _save("%s-%s%s" % (slug, kind, f[-4:]), _get(CDN % (appid, f))); ok = True
        except Exception: pass                               # Steam n'a pas toutes les images de tous les jeux
    if ok: changed()


def _sklauncher(slug):
    """Fond du lanceur lui-même, lu dans son archive (l'image la plus riche)."""
    try:
        with open(ASAR, "rb") as f:
            a = struct.unpack("<IIII", f.read(16)); files, todo = [], [("", json.loads(f.read(a[3])))]
            while todo:
                p, n = todo.pop()
                for k, v in n["files"].items():
                    if "files" in v: todo.append((p + "/" + k, v))
                    elif re.fullmatch(r"background-.*\.(webp|png|jpg)", k) and "offset" in v: files.append((v["size"], int(v["offset"]), k))
            size, at, k = max(files); f.seek(8 + a[1] + at); _save(slug + "-fond" + os.path.splitext(k)[1], f.read(size))
        changed()
    except Exception as e: print("fond de SKlauncher :", type(e).__name__)


def find(slug, name, appid=None, launcher=""):
    """{affiche, fond, logo} -> chemins connus. Cherche le reste en arrière-plan, une fois par lancement."""
    out = {}
    for kind in FILES:
        out[kind] = next((f for d in (MINE, CACHE) for f in glob.glob(os.path.join(glob.escape(d), "%s-%s.*" % (slug, kind)))), None)
    old = launcher == "SKlauncher" and out["fond"] and out["fond"].startswith(CACHE) and os.path.exists(ASAR) and os.path.getmtime(ASAR) > os.path.getmtime(out["fond"])
    if slug not in _asked and (old or not out["fond"]):       # SKlauncher change de fond selon la saison
        _asked.add(slug)
        if launcher == "SKlauncher": threading.Thread(target=_sklauncher, args=(slug,), daemon=True).start()
        elif slug not in ("minecraft", "minecraft-rust", "roblox") and providers.CFG.get("online_images", True):
            threading.Thread(target=_download, args=(slug, name, appid), daemon=True).start()
    return out
