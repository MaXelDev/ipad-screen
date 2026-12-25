"""Cartes créées par l'utilisateur dans le Studio : note, agenda, flux RSS, prévisions, commande, photos, programmes, volumes."""
import base64, datetime, glob, io, json, os, re, subprocess, time, urllib.request, zlib
import providers

WIN = providers.WIN
CHECKS = os.path.join(providers.DATA, "notes.json")       # cases cochées sur l'iPad, à part : le Studio ne les écrase jamais
ACTIONS = {}                                              # appuis de la carte Volumes -> commande


def _get(url, limit=4000000):
    if not re.match(r"(https?|webcal)://", url): raise ValueError("adresse")
    req = urllib.request.Request(re.sub("^webcal", "https", url), headers={"User-Agent": "ipad-screen"})
    with urllib.request.urlopen(req, timeout=12) as r: return r.read(limit)


# ---- Note ----
def _checks():
    try:
        with open(CHECKS, encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}


def note(c):
    """Texte simple. « # titre », « - point », « [ ] à faire » (à cocher sur l'iPad), « [x] fait »."""
    done, out = set(_checks().get(c["id"], [])), []
    for n, line in enumerate(str(c.get("text") or "").splitlines()[:60]):
        s = line.strip(); m = re.match(r"(?:-\s*)?\[([ xX]?)\]\s*(.*)", s)
        if m: out.append({"k": "todo", "t": m[2], "n": n, "done": (m[1] in ("x", "X")) != (m[2] in done)})
        elif s.startswith("#"): out.append({"k": "head", "t": s.lstrip("# ")})
        elif s.startswith("- "): out.append({"k": "dot", "t": s[2:]})
        else: out.append({"k": "text", "t": s})
    return {"lines": out}


def toggle(c, n):
    """Case touchée sur l'iPad."""
    line = next((l for l in note(c)["lines"] if l.get("n") == n), None)
    if not line: return False
    d = _checks(); mine = set(d.get(c["id"], [])); mine ^= {line["t"]}; d[c["id"]] = sorted(mine)
    os.makedirs(providers.DATA, exist_ok=True)
    with open(CHECKS + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
    os.replace(CHECKS + ".tmp", CHECKS); return True


# ---- Prévisions ----
def weather(c):
    u = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m,is_day"
         "&daily=weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max&timezone=auto&forecast_days=6" % (
             c.get("latitude") or providers.CFG["latitude"], c.get("longitude") or providers.CFG["longitude"]))
    d = json.loads(_get(u)); n, y = d["current"], d["daily"]
    names = ("lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim.")
    return {"temp": round(n["temperature_2m"]), "code": n["weather_code"], "day": n["is_day"] == 1, "hum": n["relative_humidity_2m"], "wind": round(n["wind_speed_10m"]),
            "days": [{"d": "auj." if i == 0 else names[datetime.date.fromisoformat(t).weekday()], "code": y["weather_code"][i], "min": round(y["temperature_2m_min"][i]),
                      "max": round(y["temperature_2m_max"][i]), "rain": y["precipitation_probability_max"][i]} for i, t in enumerate(y["time"])]}


# ---- Flux RSS / Atom ----
def feed(data):
    import xml.etree.ElementTree as ET
    root, out = ET.fromstring(data), []
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    for e in (e for e in root.iter() if tag(e) in ("item", "entry")):
        t = next((x for x in e if tag(x) == "title"), None)
        s = re.sub(r"<[^>]+>|\s+", " ", "".join(t.itertext()) if t is not None else "").strip()
        if s: out.append(s)
    return out


def rss(c):
    lists = [feed(_get(u)) for u in str(c.get("url") or "").split()[:4]]
    mixed = [l[i] for i in range(max(map(len, lists), default=0)) for l in lists if i < len(l)]     # une ligne de chaque flux à tour de rôle
    return {"items": mixed[:15]}


# ---- Agenda (.ics) ----
DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
def _when(params, v):
    """(date et heure locales, journée entière)"""
    m = re.fullmatch(r"(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)(Z?))?", v.strip())
    if not m: raise ValueError(v)
    d = datetime.datetime(*(int(x or 0) for x in m.groups()[:6]))
    if m[7]: return d.replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None), False
    zone = re.search(r'TZID="?([^;"]+)', params)
    if zone:
        try:
            from zoneinfo import ZoneInfo
            d = d.replace(tzinfo=ZoneInfo(zone[1])).astimezone().replace(tzinfo=None)
        except Exception: pass                             # fuseau inconnu (Windows sans tzdata) : heure telle quelle
    return d, m[4] is None


def _repeat(start, rule, until):
    """Dates d'un évènement qui se répète, jusqu'à `until`."""
    r = dict(p.split("=", 1) for p in rule.split(";") if "=" in p); step, count = max(1, int(r.get("INTERVAL", 1))), int(r.get("COUNT", 0))
    if r.get("UNTIL"): until = min(until, _when("", r["UNTIL"])[0] + datetime.timedelta(days="T" not in r["UNTIL"]))
    freq, days, n = r.get("FREQ"), [DAYS.index(d[-2:]) for d in r.get("BYDAY", "").split(",") if d[-2:] in DAYS], 0
    day = start
    for _ in range(20000):
        if day > until or (count and n >= count): return
        weeks = ((day.date() - datetime.timedelta(day.weekday())) - (start.date() - datetime.timedelta(start.weekday()))).days // 7
        months = (day.year - start.year) * 12 + day.month - start.month
        if {"DAILY": (day - start).days % step == 0 and (not days or day.weekday() in days),
            "WEEKLY": weeks % step == 0 and (day.weekday() in days if days else day.weekday() == start.weekday()),
            "MONTHLY": day.day == start.day and months % step == 0 and not days,
            "YEARLY": (day.day, day.month) == (start.day, start.month) and (day.year - start.year) % step == 0}.get(freq, day == start):
            n += 1; yield day
        day += datetime.timedelta(days=1)


def events(text, now, days=7):
    """[(début, fin, journée entière, titre, lieu)] des prochains jours."""
    found, moved, cur, depth = [], set(), None, 0
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        head, _, v = line.partition(":"); k, _, params = head.partition(";"); k = k.upper()
        if k == "BEGIN":
            if v == "VEVENT": cur, depth = {"ex": set()}, 0
            elif cur is not None: depth += 1
        elif k == "END":
            if v == "VEVENT" and cur is not None: found.append(cur); cur = None
            elif cur is not None: depth -= 1
        elif cur is not None and not depth:
            try:
                if k in ("DTSTART", "DTEND", "RECURRENCE-ID"): cur[k] = _when(params, v)
                elif k == "EXDATE": cur["ex"] |= {_when(params, x)[0] for x in v.split(",")}
                elif k in ("SUMMARY", "LOCATION", "UID", "RRULE", "STATUS"): cur[k] = re.sub(r"\\([,;\\])", r"\1", v.replace("\\n", " ").replace("\\N", " ")).strip()
            except ValueError: pass
    for e in found:
        if "RECURRENCE-ID" in e: moved.add((e.get("UID"), e["RECURRENCE-ID"][0]))
    end, out = now + datetime.timedelta(days=days), []
    for e in found:
        if "DTSTART" not in e or e.get("STATUS") == "CANCELLED": continue
        start, whole = e["DTSTART"]; length = e["DTEND"][0] - start if "DTEND" in e else datetime.timedelta(days=1 if whole else 0)
        try: dates = list(_repeat(start, e["RRULE"], end)) if e.get("RRULE") and "RECURRENCE-ID" not in e else [start]
        except ValueError: dates = [start]
        for d in dates:
            if d in e["ex"] or ("RECURRENCE-ID" not in e and (e.get("UID"), d) in moved): continue
            if d + length > now and d < end: out.append((d, d + length, whole, e.get("SUMMARY") or "(sans titre)", e.get("LOCATION") or ""))
    return sorted(out)


def agenda(c):
    now, out = datetime.datetime.now(), []
    try: urls = providers.secret("ics-" + c["id"]).split()
    except RuntimeError: return {"todo": "Colle le lien de ton agenda"}        # une adresse d'agenda privé vaut un mot de passe : coffre-fort
    for u in urls[:5]: out += events(_get(u).decode("utf-8", "replace"), now, int(c.get("days") or 7))
    names = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
    def day(d):
        n = (d.date() - now.date()).days
        return "aujourd'hui" if n < 1 else "demain" if n == 1 else "%s %d" % (names[d.weekday()], d.day)
    return {"events": [{"day": day(a), "from": "" if whole else a.strftime("%H:%M"), "to": "" if whole else b.strftime("%H:%M"), "now": a <= now and not whole, "t": t, "place": p}
                       for a, b, whole, t, p in sorted(out)[:20]]}


# ---- Commande, jauge ----
def _run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, timeout=15, stdin=subprocess.DEVNULL, cwd=os.path.expanduser("~"), creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0)
    for enc in ("utf-8", "oem" if WIN else "latin-1"):
        try: return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", r.stdout.decode(enc)).strip()
        except UnicodeDecodeError: pass
    return ""


def command(c): return {"todo": "Écris ta commande"} if not c.get("cmd") else {"text": "\n".join(_run(str(c.get("cmd") or "")).splitlines()[:14])[:1500]}


def gauge(c):
    m = re.search(r"-?\d+(?:[.,]\d+)?", _run(str(c.get("cmd") or "")))
    return {"v": float(m[0].replace(",", ".")) if m else None}


# ---- Photos ----
def photo(c):
    if not c.get("path"): return {"todo": "Choisis une image ou un dossier"}
    path = os.path.expandvars(os.path.expanduser(str(c.get("path") or "")))
    files = [path] if os.path.isfile(path) else sorted(f for f in glob.glob(os.path.join(glob.escape(path), "*")) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))) if path else []
    if not files: raise OSError("aucune image")
    turn = int(time.time() // (max(1, float(c.get("every") or 5)) * 60))
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(files[zlib.crc32(b"%d" % turn) % len(files) if c.get("shuffle") else turn % len(files)])).convert("RGB")
    im = ImageOps.fit(im, (800, 400), Image.LANCZOS, centering=(.5, .35)); b = io.BytesIO(); im.save(b, "JPEG", quality=80)
    return {"uri": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}


# ---- Programmes, volumes ----
def procs(c): return {"list": [{"n": n, "cpu": round(cpu), "mb": mb} for n, cpu, mb in providers.system.programs()[:7]]}


def mixer(c):
    out = []
    for exe, vol, muted in providers.system.app_volumes():
        i = "mix-" + (re.sub(r"[^a-z0-9]+", "-", exe.lower()).strip("-") or "x"); out.append({"id": i, "n": re.sub(r"\.exe$", "", exe, flags=re.I), "vol": vol, "mute": muted})
        for k, step in (("up", "+10"), ("down", "-10"), ("mute", "mute")): ACTIONS["%s-%s" % (i, k)] = "@volume %s %s" % (exe, step)
    return {"apps": out[:8]}


# type -> (fonction, secondes entre deux lectures ; "every" en minutes ou secondes est choisi dans le Studio)
SOURCES = {"weather": (weather, 900), "agenda": (agenda, 300), "rss": (rss, 600), "command": (command, 60), "gauge": (gauge, 10), "photo": (photo, 20), "procs": (procs, 4)}
FAST = {"note": note, "mixer": mixer}                     # lus à chaque passage : réagissent tout de suite à un appui


def data(c):
    """Données d'une carte lente, gardées en mémoire ; {"error": …} si la source ne répond pas."""
    fn, ttl = SOURCES[c["type"]]
    if c["type"] in ("command", "gauge"): ttl = max(2, float(c.get("every") or ttl))
    return providers.cached("carte " + json.dumps(c, sort_keys=True), ttl, lambda: fn(c), stale=6 * 3600 if ttl >= 300 else None)
