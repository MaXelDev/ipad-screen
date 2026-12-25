"""Vraie utilisation de Claude (session et semaine), donnée par Claude Code lui-même à sa « status line ».
Aucun mot de passe ni jeton n'est lu. Réglée dans ~/.claude/settings.json par `ipad_screen.py --claude`.
Lancé par Claude Code : lit son JSON, garde les pourcentages, affiche une ligne courte."""
import json, os, sys, time

FILE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "ipad-screen", "claude.json")
SETTINGS = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "settings.json")
NAMES = (("session", "five_hour"), ("semaine", "seven_day"))


def keep(data, now=None):
    """Enregistre ce que Claude Code vient de donner ; une fenêtre absente garde son ancienne valeur."""
    lim = data.get("rate_limits") or {}
    new = {n: {"used": lim[k]["used_percentage"], "reset": lim[k].get("resets_at") or 0, "at": now or time.time()}
           for n, k in NAMES if (lim.get(k) or {}).get("used_percentage") is not None}
    if new:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = "%s.%d" % (FILE, os.getpid())
        with open(tmp, "w") as f: json.dump({**load(), **new}, f)
        os.replace(tmp, FILE)
    return new


def load():
    try:
        with open(FILE) as f: return json.load(f)
    except (OSError, ValueError): return {}


def usage(now=None):
    """Pour l'iPad. Après la remise à zéro, on ne sait plus : 0 % en attendant le prochain message."""
    now, out = now or time.time(), {}
    for n, v in load().items():
        done = v["reset"] and now >= v["reset"]
        out[n] = {"used": 0 if done else round(v["used"]), "reset": "" if done or not v["reset"] else time.strftime("%d/%m à %H:%M", time.localtime(v["reset"])),
                  "seen": time.strftime("%H:%M" if now - v["at"] < 43200 else "%d/%m", time.localtime(v["at"])) if now - v["at"] > 1200 else ""}
    return out or ({"wait": True} if installed() else {"off": True})


def installed():
    try:
        with open(SETTINGS, encoding="utf-8") as f: return "claude_usage.py" in str((json.load(f).get("statusLine") or {}).get("command", ""))
    except (OSError, ValueError, AttributeError): return False


def install(python, on=True):
    """Ajoute (ou retire) la status line. Ne remplace jamais celle de quelqu'un d'autre."""
    try:
        with open(SETTINGS, encoding="utf-8") as f: s = json.load(f)
    except FileNotFoundError: s = {}
    old = s.get("statusLine"); mine = bool(old) and "claude_usage.py" in str(old.get("command", ""))
    if old and not mine: return "Claude Code a déjà une status line : rien changé."
    if not on:
        if not mine: return "rien à retirer"
        del s["statusLine"]
    else: s["statusLine"] = {"type": "command", "command": '"%s" "%s"' % (python.replace("\\", "/"), os.path.abspath(__file__).replace("\\", "/"))}
    if os.path.exists(SETTINGS):
        with open(SETTINGS, encoding="utf-8") as f, open(SETTINGS + ".ipad-screen-backup", "w", encoding="utf-8") as b: b.write(f.read())
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    with open(SETTINGS + ".tmp", "w", encoding="utf-8") as f: json.dump(s, f, indent=2, ensure_ascii=False)
    os.replace(SETTINGS + ".tmp", SETTINGS)
    return "fait"


if __name__ == "__main__":
    try: keep(json.loads(sys.stdin.buffer.read() or b"{}"))
    except Exception: pass                        # ne jamais gêner Claude Code
    print("  ·  ".join("%s %d %%" % (n, v["used"]) for n, v in usage().items() if n != "wait"))
