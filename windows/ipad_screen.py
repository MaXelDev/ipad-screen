"""Lanceur Windows d'iPad Screen (installé avec son propre Python).
  (rien)            lance le dashboard en arrière-plan       --auto  pareil, sans message (démarrage de Windows)
  --stop            l'arrête                                 --setup crée les réglages d'exemple
  --secret NOM      range un mot de passe dans le Gestionnaire d'identification
  --discord         relie Discord (salon vocal, bruitages)
  --claude [off]    affiche la vraie utilisation de Claude Code (ou l'enlève)
  --install-app     copie l'app sur l'iPad par SSH, à travers le câble"""
import ctypes, getpass, io, json, os, shutil, socket, subprocess, sys, tarfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE if os.path.isdir(os.path.join(HERE, "dashboard")) else os.path.dirname(HERE)     # installé, sinon dépôt
DASH, APP = os.path.join(ROOT, "dashboard"), os.path.join(ROOT, "app")
sys.path.insert(0, DASH)
DATA = os.path.join(os.environ["APPDATA"], "ipad-screen")
LOG = os.path.join(DATA, "ipaddash.log")
APPLE = "https://apps.microsoft.com/detail/9np83lwlpz9k"
EVENT = "Local\\ipad-screen-stop"        # existe tant que le dashboard tourne ; le déclencher l'arrête
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateEventW.restype = k32.OpenEventW.restype = ctypes.c_void_p
for f in (k32.SetEvent, k32.CloseHandle): f.argtypes = [ctypes.c_void_p]
k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]


def box(text, kind=0x40): return ctypes.windll.user32.MessageBoxW(None, text, "iPad Screen", kind | 0x10000)


def running():
    h = k32.OpenEventW(2, False, EVENT)
    if h: k32.CloseHandle(h)
    return bool(h)


def stop():
    h = k32.OpenEventW(2, False, EVENT)
    if h: k32.SetEvent(h); k32.CloseHandle(h)
    for _ in range(50):
        if not running(): return True
        time.sleep(.1)
    return False


def setup():
    """Réglages perso : créés une fois, jamais écrasés."""
    os.makedirs(DATA, exist_ok=True)
    for name, example in (("config", "config.windows.example.json"), ("buttons", "buttons.windows.example.json")):
        path = os.path.join(DATA, name + ".json")
        if not os.path.exists(path): shutil.copyfile(os.path.join(DASH, example), path)


def check_settings():
    for name in ("config", "buttons"):
        path = os.path.join(DATA, name + ".json")
        try:
            with open(path, encoding="utf-8-sig") as f: json.load(f)
        except ValueError as e: return "%s : JSON invalide.\n%s" % (path, e)
    return None


def start(auto):
    stop_event = k32.CreateEventW(None, True, False, EVENT)
    if ctypes.get_last_error() == 183:           # existe déjà
        if not auto: box("Le dashboard tourne déjà.\nPour le relancer : « iPad Screen - Arrêter », puis « iPad Screen ».")
        return 0
    setup()
    # le journal repart de zéro à chaque lancement
    sys.stdout = sys.stderr = open(LOG, "w", encoding="utf-8", buffering=1)
    bad = check_settings()
    if bad: print(bad); box(bad, 0x10); return 1

    def wait():
        k32.WaitForSingleObject(stop_event, 0xFFFFFFFF); print("arrêt demandé"); os._exit(0)
    threading.Thread(target=wait, daemon=True).start()
    import usbmux
    try: found = usbmux.devices()
    except OSError as e:
        print(e)
        if not auto and box("Le service USB d'Apple est absent ou arrêté. Installe « Appareils Apple » (gratuit, Microsoft Store), "
                            "ouvre-le une fois, puis branche l'iPad.\n\nOuvrir la page du Store ?", 0x34) == 6: os.startfile(APPLE)
    else:
        print("iPad branchés :", len(found))
    try:
        import push_cable
        push_cable.main()
    except Exception:
        import traceback; traceback.print_exc()
        if not auto: box("Le dashboard s'est arrêté sur une erreur. Journal :\n" + LOG, 0x10)
        return 1


def secret(name):
    import keyring, providers
    value = getpass.getpass("%s (rien ne s'affiche) : " % name)
    if not value: print("rien d'enregistré"); return 1
    keyring.set_password(providers.CFG["secrets_service"], name, value); print("enregistré"); return 0


def link_discord():
    """Assistant : l'application Discord personnelle, son identifiant et son secret."""
    import keyring, providers
    print("""Pour voir ton salon vocal et y jouer des bruitages, Discord demande une application à ton nom (gratuit, 2 minutes).

 1. La page de Discord s'ouvre : clique « New Application », donne un nom, valide.
    Si on te demande un propriétaire (Team), choisis « Personal » : Discord refuse les applications d'une équipe.
 2. Menu « OAuth2 » : dans « Redirects », clique « Add Redirect », écris  http://localhost
    puis le bouton vert « Save Changes » en bas. Recharge la page : l'adresse doit encore y être.
 3. Sur cette même page, copie le « Client ID », puis clique « Reset Secret » et copie le « Client Secret ».
""")
    input("Entrée pour ouvrir la page"); os.startfile("https://discord.com/developers/applications")
    cid = input("Client ID : ").strip()
    if not (cid.isdigit() and 15 < len(cid) < 25): print("Ce n'est pas un Client ID (une longue suite de chiffres)."); return 1
    value = getpass.getpass("Client Secret (rien ne s'affiche, colle puis Entrée) : ").strip()
    if not value: print("Rien d'enregistré."); return 1
    import discord_rpc
    problem = discord_rpc.check(cid, value)
    if problem: print("\n" + problem + "\nRien d'enregistré."); return 1
    setup(); path = os.path.join(DATA, "config.json")
    with open(path, encoding="utf-8-sig") as f: c = json.load(f)
    c["discord_client_id"] = cid
    with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(c, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)
    keyring.set_password(c["secrets_service"], "discord_client_secret", value)
    try: keyring.delete_password(c["secrets_service"], "discord_refresh_token")      # autorisation d'une ancienne application
    except keyring.errors.PasswordDeleteError: pass
    print("Enregistré. Relance du dashboard : accepte la demande qui va s'afficher dans Discord.")
    stop(); subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "pythonw.exe"), os.path.abspath(__file__), "--auto"]); return 0


# ---- App iPad ----
def tunnel(port):
    """Port local relié au port de l'iPad par le câble."""
    import usbmux
    def pipe(a, b):
        try:
            while d := a.recv(65536): b.sendall(d)
        except OSError: pass
        for s in (a, b):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
    def serve():
        while True:
            c = srv.accept()[0]
            try: d = usbmux.connect(port)
            except OSError: c.close(); continue
            for a, b in ((c, d), (d, c)): threading.Thread(target=pipe, args=(a, b), daemon=True).start()
    srv = socket.create_server(("127.0.0.1", 0)); threading.Thread(target=serve, daemon=True).start()
    return srv.getsockname()[1]


REMOTE = """set -e
command -v ldid >/dev/null || { echo "il manque ldid sur l'iPad : Cydia > Link Identity Editor"; exit 1; }
A=/Applications/iPadScreen.app; mkdir -p $A; cd $A; tar xf -
ldid -Sent.plist iPadScreen.new; chmod 755 iPadScreen.new; mv -f iPadScreen.new iPadScreen; rm -f ent.plist
su mobile -c uicache; killall iPadScreen 2>/dev/null || true; sleep 1; uiopen ipadscreen:// || true; echo "app installee"
"""


def package():
    """Archive tar de l'app, prête à déplier dans /Applications/iPadScreen.app."""
    import build_embedded
    res = os.path.join(APP, "iPadScreen", "Resources")
    files = {f: os.path.join(res, f) for f in sorted(os.listdir(res)) if f != "dashboard.html"}
    files.update({"iPadScreen.new": os.path.join(APP, "prebuilt", "iPadScreen"), "ent.plist": os.path.join(APP, "ent.plist")})
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w", format=tarfile.USTAR_FORMAT) as t:
        def add(name, data):
            i = tarfile.TarInfo(name); i.size, i.mode, i.mtime = len(data), 0o644, int(time.time()); t.addfile(i, io.BytesIO(data))
        for name, path in files.items():
            with open(path, "rb") as f: add(name, f.read())
        add("dashboard.html", build_embedded.build()[0].encode())
    return out.getvalue()


def install_app():
    import usbmux
    ssh = shutil.which("ssh") or os.path.join(os.environ["SystemRoot"], "System32", "OpenSSH", "ssh.exe")
    if not os.path.exists(ssh): print("ssh absent : Paramètres > Système > Fonctionnalités facultatives > Client OpenSSH"); return 1
    try: usbmux.connect(22).close()
    except OSError as e:
        print("iPad injoignable :", e if "app fermée" not in str(e) else "OpenSSH n'est pas installé ou pas actif (Cydia > OpenSSH)"); return 1
    base = [ssh, "-p", str(tunnel(22)), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=NUL", "-o", "LogLevel=ERROR",
            "-o", "HostKeyAlgorithms=+ssh-rsa", "-o", "PubkeyAuthentication=no",
            "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1", "-o", "Ciphers=+aes128-cbc,3des-cbc"]
    print("OpenSSH arrive avec un mot de passe connu de tous : alpine")
    if input("Le changer maintenant (conseillé, à faire une fois) ? [o/N] ").strip().lower().startswith("o"):
        print("Tape le mot de passe actuel, puis deux fois le nouveau pour root, puis deux fois pour mobile.")
        if subprocess.run([*base, "-t", "root@127.0.0.1", "passwd root && passwd mobile"]).returncode: return 1
    print("Copie de l'app. Mot de passe root de l'iPad :")
    return subprocess.run([*base, "root@127.0.0.1", REMOTE], input=package()).returncode


def main():
    a = sys.argv[1:] or ["--start"]
    if a[0] in ("--start", "--auto"): return start(a[0] == "--auto")
    if a[0] == "--stop": return 0 if stop() else 1
    if a[0] == "--setup": setup(); return 0
    if a[0] == "--secret" and len(a) == 2: return secret(a[1])
    if a[0] == "--discord": code = link_discord(); input("Entrée pour fermer"); return code
    if a[0] == "--claude":
        import claude_usage
        done = claude_usage.install(sys.executable.replace("pythonw", "python"), a[1:] != ["off"])
        if sys.stdout: print(done)
        return 0
    if a[0] == "--install-app":
        code = install_app(); print("Terminé." if not code else "Échec, rien n'a été cassé : corrige puis recommence.")
        input("Entrée pour fermer"); return code
    print(__doc__); return 2


if __name__ == "__main__": sys.exit(main())
