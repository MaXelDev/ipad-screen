"""Mise en page du dashboard : pages, cartes, mesures, thème. Réglée par l'app « iPad Screen Studio », gardée dans layout.json.
Tout ce qui est inconnu ou impossible sur ce système est ignoré : un fichier abîmé ne doit jamais casser l'iPad."""
import base64, io, os, re
import providers

ROWS = ("top", "stats", "bottom")
# carte fournie -> données à demander
BUILTIN = {"clock": ("weather",), "media": ("now_playing", "art", "volume"), "games": ("playing", "games", "sounds"), "discord": ("discord",), "sounds": ("sounds",),
           "claude": ("quota", "cube"), "trams": ("transport",), "notion": ("notion",), "mail": ("mail",)}
STATS = {"cpu": (), "ram": (), "temp": (), "gpu": (), "disk": (), "net": ("ping",), "ping": ("ping",), "battery": ()}
# carte créée par l'utilisateur -> réglages que l'iPad a le droit de voir (jamais une commande, une adresse ni un dossier)
TYPES = {"note": (), "weather": (), "agenda": (), "rss": (), "countdown": ("events",), "command": ("big",), "photo": (), "procs": (), "mixer": (),
         "graph": ("curves",), "timer": ("work", "rest"), "launcher": (), "gauge": ("unit", "max")}
LOCAL = ("graph", "timer", "countdown", "launcher")       # l'iPad se débrouille seul, rien à lui envoyer ensuite
WINDOWS_ONLY = {"games"}
COLOR = re.compile(r"#[0-9a-fA-F]{6}")
IDENT = re.compile(r"[a-z0-9-]{1,40}")


def default(cfg, win):
    """Sans layout.json : le dashboard d'origine (jeu ou travail)."""
    if win and cfg.get("mode") == "gaming":
        page = {"id": "jeu", "name": "Jeu", "stats": ["cpu", "ram", "temp", "gpu", "net"], "bottom": [{"id": "games", "size": 2}, {"id": "discord", "size": 1}, {"id": "claude", "size": 1}]}
    else:
        page = {"id": "travail", "name": "Travail", "stats": ["cpu", "ram", "temp", "disk", "net"], "bottom": [{"id": i, "size": 2} for i in ("trams", "notion", "mail", "claude")]}
    return {"pages": [{**page, "top": [{"id": "clock"}, {"id": "media", "size": 2}]}], "cards": []}


def _num(v, low, high, other):
    try: return max(low, min(high, float(v)))
    except (TypeError, ValueError): return other


def _dicts(v): return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def clean(raw, cfg, win):
    """Mise en page sûre à partir de ce que contient le fichier."""
    if not isinstance(raw, dict) or not _dicts(raw.get("pages")): raw = {**(raw if isinstance(raw, dict) else {}), "pages": default(cfg, win)["pages"]}
    cards = {}
    for c in _dicts(raw.get("cards")):
        i = str(c.get("id"))
        if IDENT.fullmatch(i) and i not in BUILTIN and i not in STATS and c.get("type") in TYPES and (win or c["type"] not in WINDOWS_ONLY): cards[i] = {**c, "id": i}
    pages = []
    for n, p in enumerate(_dicts(raw["pages"])[:9]):
        seen, page = set(), {"id": str(p.get("id") or n), "name": str(p.get("name") or "Page %d" % (n + 1)), "auto": "game" if p.get("auto") == "game" else "", "deck": p.get("deck") is not False}
        for row in ROWS:
            page[row] = []
            for c in p.get(row) if isinstance(p.get(row), list) else []:
                c = {"id": c} if isinstance(c, str) else c if isinstance(c, dict) else {}
                i = c.get("id"); gauge = i in STATS or cards.get(i, {}).get("type") == "gauge"
                if i in seen or gauge != (row == "stats") or not (i in BUILTIN or i in STATS or i in cards) or (not win and i in WINDOWS_ONLY): continue
                if i == "games" and row == "top": continue                       # trop haut pour cette rangée
                seen.add(i); item = {"id": i, "size": int(_num(c.get("size"), 1, 3, 2))}
                if COLOR.fullmatch(str(c.get("color") or "")): item["color"] = c["color"]
                if c.get("title"): item["title"] = str(c["title"])[:40]
                page[row].append(item)
        pages.append(page)
    return {"pages": pages, "cards": cards, "theme": raw.get("theme") if isinstance(raw.get("theme"), dict) else {},
            "clock": raw.get("clock") if isinstance(raw.get("clock"), dict) else {}, "night": raw.get("night") if isinstance(raw.get("night"), dict) else {}}


def used(lay):
    """Cartes et mesures posées sur au moins une page."""
    return {c["id"] for p in lay["pages"] for r in ROWS for c in p[r]}


def sources(lay):
    """Données à préparer : rien n'est demandé pour une carte absente."""
    out = {"stats"}
    for i in used(lay): out.update(BUILTIN.get(i, STATS.get(i, ())))
    return out


_walls = {}
def wallpaper(t):
    """Fond d'écran à la taille de l'iPad, flouté et assombri ici : l'iPad 2 n'a qu'une image à afficher."""
    path = os.path.expandvars(os.path.expanduser(str(t.get("wallpaper") or "")))
    if not path: return ""
    try: key = (path, os.path.getmtime(path), _num(t.get("blur"), 0, 30, 0), _num(t.get("dim"), 0, 90, 30))
    except OSError: return ""
    if key not in _walls:
        try:
            from PIL import Image, ImageFilter, ImageOps
            im = ImageOps.fit(ImageOps.exif_transpose(Image.open(path)).convert("RGB"), (1024, 768), Image.LANCZOS)
            if key[2]: im = im.filter(ImageFilter.GaussianBlur(key[2]))
            im = im.point(lambda v: int(v * (1 - key[3] / 100)))
            b = io.BytesIO(); im.save(b, "JPEG", quality=82)
            _walls.clear(); _walls[key] = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
        except Exception as e: print("fond d'écran illisible :", type(e).__name__); _walls[key] = ""
    return _walls[key]


VAR = re.compile(r"--[a-z]{1,10}"); VALUE = re.compile(r"#[0-9a-fA-F]{6}|rgba\(\d{1,3},\d{1,3},\d{1,3},[01]?\.?\d{1,3}\)|\d{1,2}px")
def view(lay, menu):
    """Ce que voit l'iPad. menu : fonction qui prépare les boutons d'une carte Raccourcis."""
    cards = []
    for c in lay["cards"].values():
        o = {"id": c["id"], "type": c["type"], "title": str(c.get("title") or ""), **{k: c[k] for k in TYPES[c["type"]] if k in c}}
        if c["type"] == "launcher": o["buttons"] = menu(_dicts(c.get("buttons")))
        cards.append(o)
    t, n, k = lay["theme"], lay["night"], lay["clock"]
    ok = lambda h: bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(h)))
    return {"pages": lay["pages"], "cards": cards, "clock": {"seconds": k.get("seconds") is not False, "h12": k.get("h12") is True},
            "night": {"from": n["from"], "to": n["to"], "level": _num(n.get("level"), 0, 95, 60)} if n.get("on") and ok(n.get("from")) and ok(n.get("to")) else None,
            "wall": wallpaper(t),
            "theme": {"vars": {a: v for a, v in (t.get("vars") or {}).items() if VAR.fullmatch(a) and VALUE.fullmatch(str(v))} if isinstance(t.get("vars"), dict) else {},
                      "fx": t.get("fx") if t.get("fx") in ("snow", "rain", "stars", "embers") else ""}}
