#!/usr/bin/env python3
"""Sources de données du dashboard. Stdlib seule, lecture seule partout.
Réglages : config.json (sinon config.example.json). Secrets : trousseau (secret-tool), lus au moment de la requête."""
import json, os, time, base64, subprocess, urllib.request, urllib.parse, imaplib, email, datetime, re


WIN = os.name == "nt"
if WIN:
    import win; system = win
else: import linux as system
DATA = win.DATA if WIN else os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ipad-screen")      # réglages perso


def load(name, default=None):
    """name.json (réglages perso, hors git : %APPDATA%\\ipad-screen ou ~/.config/ipad-screen), sinon l'exemple."""
    here = os.path.dirname(os.path.abspath(__file__))
    files = [os.path.join(DATA, name + ".json")] + ([os.path.join(here, name + ".windows.example.json")] if WIN else
             [os.path.join(here, name + ".json"), os.path.join(here, name + ".example.json")])      # avant : à côté du code
    path = next((f for f in files if os.path.exists(f)), None)
    if not path: return default
    with open(path, encoding="utf-8-sig") as f: return json.load(f)


CFG = load("config")
OFF = {"off": True}        # carte non configurée
_cache = {}
def cached(key, ttl, fn, retry=30, stale=None):
    """Garde le résultat ttl secondes. En cas d'échec : dernière bonne valeur si elle a moins de
    stale secondes (défaut 3 ttl), et nouvel essai au bout de retry secondes."""
    now = time.time()
    e = _cache.get(key)                 # (prochain essai, date de la bonne valeur, valeur)
    if e and now < e[0]:
        return e[2]
    try:
        v = fn(); _cache[key] = (now + ttl, now, v)
    except Exception as ex:
        good = e and e[1] and now - e[1] < (stale or 3 * ttl)
        v = e[2] if good else {"error": type(ex).__name__}
        _cache[key] = (now + min(ttl, retry), e[1] if good else 0, v)
    return v

def secret(k):
    if WIN:
        s = win.secret(CFG["secrets_service"], k)
        if not s: raise RuntimeError("secret manquant: " + k)
        return s
    out = subprocess.run(["secret-tool", "lookup", "service", CFG["secrets_service"], "key", k],
                         capture_output=True, timeout=8)
    s = out.stdout.decode().strip()
    if not s: raise RuntimeError("secret manquant: " + k)
    return s

def _get(url, headers=None, timeout=12):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

# ---- Météo (Open-Meteo, étendue) ----
def weather():
    def f():
        u = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
             "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day"
             "&daily=temperature_2m_min,temperature_2m_max,precipitation_probability_max"
             "&timezone=auto&forecast_days=1" % (CFG["latitude"], CFG["longitude"]))
        d = _get(u); c = d["current"]; dy = d["daily"]
        return {"temp": c["temperature_2m"], "feels": c["apparent_temperature"],
                "humidity": c["relative_humidity_2m"], "wind": c["wind_speed_10m"],
                "code": c["weather_code"], "is_day": c["is_day"] == 1,
                "min": dy["temperature_2m_min"][0], "max": dy["temperature_2m_max"][0],
                "rain": (dy["precipitation_probability_max"] or [None])[0]}
    return cached("weather", 540, f)

# ---- Transport TCL (data.grandlyon.com, Basic auth) ----
def next_departures(values, now, n=2):
    deps = []
    for v in values:
        if v.get("ligne") not in CFG["trams"]["lines"]: continue
        try: t = datetime.datetime.strptime(v["heurepassage"], "%Y-%m-%d %H:%M:%S")
        except (KeyError, ValueError): continue
        mins = int((t - now).total_seconds() // 60)
        if mins >= -1:
            deps.append({"line": v["ligne"], "dir": v.get("direction", ""), "min": max(mins, 0), "at": t.strftime("%H:%M")})
    return sorted(deps, key=lambda d: d["min"])[:n]

def transport():
    if not CFG.get("trams"): return OFF
    def f():
        creds = secret("grandlyon_user") + ":" + secret("grandlyon_password")
        auth = "Basic " + base64.b64encode(creds.encode()).decode()
        groups = []
        now = datetime.datetime.now()
        for sid in CFG["trams"]["stop_ids"]:     # un id d'arrêt = un quai = un sens
            u = ("https://data.grandlyon.com/fr/datapusher/ws/rdata/tcl_sytral.tclpassagearret/all.json"
                 "?field=id&value=%d&maxfeatures=100" % sid)
            groups.append(next_departures(_get(u, {"Authorization": auth}).get("values", []), now))
        return {"by_dir": [{"deps": g} for g in groups if g]}
    return cached("transport", 20, f)

# ---- Notion : tâches du jour + prochain examen ----
def _notion_query(token, db, body):
    req = urllib.request.Request("https://api.notion.com/v1/databases/%s/query" % db,
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + token, "Notion-Version": "2022-06-28",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.load(r).get("results", [])

def _txt(page, prop):
    p = page["properties"].get(prop, {})
    arr = p.get("title") or p.get("rich_text")
    if arr: return "".join(t.get("plain_text", "") for t in arr)
    sel = p.get("select") or p.get("status") or {}
    return sel.get("name", "") if isinstance(sel, dict) else ""

def notion():
    c = CFG.get("notion")
    if not c: return OFF
    def f():
        token = secret("notion_token")
        today = datetime.date.today().isoformat()
        kind, done = c["kind"], c["done"]
        rows = _notion_query(token, c["database"], {"filter": {"and": [
            {"property": c["date"], "date": {"equals": today}},
            {"property": kind, "select": {"does_not_equal": c["exam"]}}]}})
        tasks = [{"title": _txt(p, c["title"]), "subject": _txt(p, kind), "done": _txt(p, c["status"]) == done} for p in rows]
        ex = _notion_query(token, c["database"], {"filter": {"and": [
            {"property": kind, "select": {"equals": c["exam"]}},
            {"property": c["date"], "date": {"on_or_after": today}},
            {"property": c["status"], "status": {"does_not_equal": done}}]},
            "sorts": [{"property": c["date"], "direction": "ascending"}], "page_size": 1})
        exam = None
        if ex:
            d = ex[0]["properties"][c["date"]]["date"]["start"][:10]
            days = (datetime.date.fromisoformat(d) - datetime.date.today()).days
            exam = {"title": _txt(ex[0], c["title"]), "date": d, "days": days}
        return {"tasks": tasks, "exam": exam}
    return cached("notion", 120, f)

# ---- Mail ----
def _gmail_token():
    u = urllib.parse.urlencode({"grant_type": "refresh_token",
        "client_id": secret("gmail_client_id"), "client_secret": secret("gmail_client_secret"),
        "refresh_token": secret("gmail_refresh_token")}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=u)
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.load(r)["access_token"]

def _gmail_subjects(tok, label_name, n=6):
    api = "https://gmail.googleapis.com/gmail/v1/users/me"
    labels = _get(api + "/labels", {"Authorization": "Bearer " + tok})["labels"]
    lid = next((l["id"] for l in labels if l["name"] == label_name), None)
    if not lid:
        return []
    d = _get(api + "/messages?labelIds=%s&labelIds=UNREAD&maxResults=%d" % (lid, n), {"Authorization": "Bearer " + tok})
    out = []
    for m in d.get("messages", [])[:n]:
        md = _get(api + "/messages/%s?format=metadata&metadataHeaders=Subject" % m["id"],
                  {"Authorization": "Bearer " + tok})
        hs = md.get("payload", {}).get("headers", [])
        out.append(next((h["value"] for h in hs if h["name"].lower() == "subject"), "(sans objet)"))
    return out

def _imap_subjects(s, folder, n=6):
    import email.header
    typ, _ = s.select('"%s"' % folder, readonly=True)
    if typ != "OK":
        return []
    typ, data = s.search(None, "ALL")
    if typ != "OK" or not data or not data[0]:
        return []
    out = []
    for i in reversed(data[0].split()[-n:]):
        typ, d = s.fetch(i, "(BODY[HEADER.FIELDS (SUBJECT)])")
        if typ == "OK" and d and d[0]:
            raw = email.message_from_bytes(d[0][1])["Subject"] or "(sans objet)"
            try:
                raw = str(email.header.make_header(email.header.decode_header(raw)))
            except Exception:
                pass
            out.append(raw)
    return out

def gmail_into(items, err):
    try:
        for subj in _gmail_subjects(_gmail_token(), CFG["gmail"]["label"]):
            items.append({"src": "Gmail", "subject": subj})
    except Exception:
        err.append("Gmail")

def imap_into(items, err):
    c = CFG["imap"]
    try:
        s = imaplib.IMAP4_SSL(c["host"], c.get("port", 993))
        k = c.get("secret", "imap")
        s.login(secret(k + "_user"), secret(k + "_password"))
        for subj in _imap_subjects(s, c["folder"]):
            items.append({"src": c["name"], "subject": subj})
        s.logout()
    except Exception:
        err.append(c["name"])

def mail():
    g, i = CFG.get("gmail"), CFG.get("imap")
    if not g and not i: return OFF
    def f():
        items = []
        err = []
        if g: gmail_into(items, err)
        if i: imap_into(items, err)
        return {"urgent": items, "errors": err}
    return cached("mail", 120, f)

# ---- Quota Claude (commande locale au choix, format décrit dans le README) ----
def quota():
    if not CFG.get("quota_cmd"): return OFF
    def f():
        out = subprocess.run(CFG["quota_cmd"],
                             capture_output=True, timeout=15, creationflags=win.HIDDEN if WIN else 0).stdout.decode()
        res = {}
        for line in out.splitlines():
            m = re.search(r"(session|semaine)\s*:\s*(\d+)\s*%\s*utilis", line)
            r2 = re.search(r"remise à zéro le ([0-9/]+ à [0-9h:]+)", line)
            if m: res[m.group(1)] = {"used": int(m.group(2)), "reset": (r2.group(1) if r2 else "")}
        if not res: raise RuntimeError("quota illisible")
        return res
    return cached("quota", 300, f, retry=300, stale=3600)   # API limitée : 429 si on insiste

