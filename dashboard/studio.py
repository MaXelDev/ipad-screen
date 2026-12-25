"""Petits services pour l'app de réglages (iPad Screen Studio). Une commande par lancement, réponse en JSON sur la sortie.
Les mots de passe arrivent par l'entrée standard et ne ressortent jamais : on peut seulement demander s'ils existent."""
import base64, json, os, subprocess, sys, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
WIN = os.name == "nt"
LAUNCHER = next((p for p in (os.path.join(ROOT, "ipad_screen.py"), os.path.join(ROOT, "windows", "ipad_screen.py")) if os.path.exists(p)), "")


def say(o): print(json.dumps(o, ensure_ascii=True), flush=True)


def apps():
    import providers
    say(sorted(providers.system.apps(), key=str.lower))


def icons(names):
    """Une ligne par app : {"name", "png"}. Au fur et à mesure, la liste peut être longue."""
    import providers
    for n in names or sorted(providers.system.apps(), key=str.lower):
        try: say({"name": n, "png": base64.b64encode(providers.system.icon_png(n, 64)).decode()})
        except Exception: say({"name": n, "png": ""})


# ---- Coffre-fort du système ----
def _service():
    import providers
    return providers.CFG.get("secrets_service") or "ipad-screen"


def secret_state(names):
    import providers
    def known(n):
        try: return bool(providers.secret(n))
        except Exception: return False
    say({n: known(n) for n in names})


def secret_set(name):
    value = sys.stdin.buffer.read().decode("utf-8").strip()
    if WIN:
        import keyring
        if value: keyring.set_password(_service(), name, value)
        else:
            try: keyring.delete_password(_service(), name)
            except keyring.errors.PasswordDeleteError: pass
    else:
        import linux
        if value: linux.set_password(_service(), name, value)
        else: linux.delete_password(_service(), name)
    say({"ok": True})


def discord(cid):
    """Relie l'application Discord de l'utilisateur (Linux ; sous Windows : ipad_screen.py --discord). Le secret arrive par l'entrée standard."""
    import discord_rpc, linux, providers
    value, cid = sys.stdin.buffer.read().decode("utf-8").strip(), cid.strip()
    if not (cid.isdigit() and 15 < len(cid) < 25): return say({"error": "Ce n'est pas un Client ID : c'est une longue suite de chiffres."})
    if not value: return say({"error": "Il manque le Client Secret."})
    problem = discord_rpc.check(cid, value)
    if problem: return say({"error": problem})
    linux.set_password(_service(), "discord_client_secret", value); linux.delete_password(_service(), "discord_refresh_token")      # autorisation d'une ancienne application
    c, path = providers.load("config"), os.path.join(providers.DATA, "config.json"); c["discord_client_id"] = cid; c.setdefault("secrets_service", _service())
    os.makedirs(providers.DATA, exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(c, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path); engine("restart")


def geocode(text):
    import cards
    d = json.loads(cards._get("https://geocoding-api.open-meteo.com/v1/search?count=6&language=fr&name=" + urllib.parse.quote(text)))
    say([{"name": ", ".join(x for x in (r["name"], r.get("admin1"), r.get("country")) if x), "latitude": round(r["latitude"], 3), "longitude": round(r["longitude"], 3)} for r in d.get("results", [])])


# ---- Dashboard : marche, arrêt, démarrage avec le PC ----
def running():
    import providers
    try:
        with open(os.path.join(providers.DATA, "studio.json")) as f: port = json.load(f)["port"]
        import socket
        socket.create_connection(("127.0.0.1", port), timeout=1).close(); return True
    except (OSError, ValueError, KeyError): return False


def _python(name): p = os.path.join(os.path.dirname(sys.executable), name); return p if os.path.exists(p) else sys.executable


def engine(what):
    if what in ("stop", "restart"):
        if WIN: subprocess.run([_python("pythonw.exe"), LAUNCHER, "--stop"], timeout=20)
        else: subprocess.run(["bash", "-c", 'source "$1"; IpadStop', "studio", os.path.join(ROOT, "shell", "ipad.sh")], timeout=20, stdout=subprocess.DEVNULL)
        for _ in range(30):
            if not running(): break
            time.sleep(.2)
    if what in ("start", "restart") and not running():
        quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if WIN: subprocess.Popen([_python("pythonw.exe"), LAUNCHER, "--auto"], creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True, **quiet)
        else:
            os.makedirs(os.path.expanduser("~/.cache"), exist_ok=True)
            with open(os.path.expanduser("~/.cache/ipaddash.log"), "w") as log:
                subprocess.Popen([os.path.join(ROOT, "pc-pipeline", "dashboard-cable.sh")], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        for _ in range(60):
            if running(): break
            time.sleep(.25)
    say({"on": running()})


def autostart(what):
    if WIN:
        import winreg
        path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
            if what == "on": winreg.SetValueEx(k, "iPad Screen", 0, winreg.REG_SZ, '"%s" "%s" --auto' % (_python("pythonw.exe"), LAUNCHER))
            if what == "off":
                try: winreg.DeleteValue(k, "iPad Screen")
                except OSError: pass
            try: winreg.QueryValueEx(k, "iPad Screen"); on = True
            except OSError: on = False
    else:
        f = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "autostart", "ipad-screen.desktop")
        if what == "on":
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "w") as o: o.write('[Desktop Entry]\nType=Application\nName=iPad Screen\nExec="%s"\n' % os.path.join(ROOT, "pc-pipeline", "dashboard-cable.sh"))
        if what == "off" and os.path.exists(f): os.remove(f)
        on = os.path.exists(f)
    say({"on": on})


def claude(what):
    import claude_usage
    note = claude_usage.install(sys.executable.replace("pythonw", "python"), what == "on") if what in ("on", "off") else ""
    say({"on": claude_usage.installed(), "note": note})


def main(a):
    one = a[1] if len(a) > 1 else ""
    todo = {"apps": apps, "icons": lambda: icons(a[1:]), "secret-state": lambda: secret_state(a[1:]), "secret-set": lambda: secret_set(one), "geocode": lambda: geocode(one),
            "engine": lambda: engine(one), "autostart": lambda: autostart(one), "claude": lambda: claude(one), "discord": lambda: discord(one)}
    if not a or a[0] not in todo: print(__doc__); return 2
    try: todo[a[0]]()
    except Exception as e: say({"error": type(e).__name__ + (" : " + str(e) if a[0] != "secret-set" else "")}); return 1
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
