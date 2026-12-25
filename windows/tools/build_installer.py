"""Fabrique les fichiers d'une release dans dist/ (Windows) :
    python -m venv windows\\.venv
    windows\\.venv\\Scripts\\python windows\\tools\\build_installer.py 1.0.0
- iPadScreen-Setup-<version>.exe : l'app, son propre Python (paquet embarqué de python.org) et ses bibliothèques.
- ipad-screen-<version>-linux.tar.gz : le dépôt au dernier commit, sans la partie Windows (install.sh y compile le Studio).
Il faut Inno Setup 6 (winget install JRSoftware.InnoSetup) et Rust (rustup) pour le Studio."""
import hashlib, os, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD, DIST = ROOT / "windows" / "build", ROOT / "dist"
OUT = BUILD / "app"
SITE = OUT / "runtime" / "Lib" / "site-packages"
PYTHON = "3.14.2"
PYTHON_SHA256 = "f05e28d161c6b15af64a7cb7f08b4a22b3a6b03eee71baee24ea557b3bdd5798"
# Liste fermée : les réglages perso (config.json, buttons.json) ne peuvent pas partir dans l'installateur.
FILES = ["LICENSE", "README.md", "app/ent.plist", "app/prebuilt/iPadScreen"] + ["dashboard/" + f for f in (
    "app.js", "index.html", "style.css", "build_embedded.py", "cube.py", "providers.py", "push_cable.py", "server.py",
    "usbmux.py", "win.py", "layout.py", "cards.py", "studio.py", "games.py", "discord_rpc.py", "sounds.py", "art.py", "claude_usage.py", "config.windows.example.json", "buttons.windows.example.json")] + [
    "app/iPadScreen/Resources/" + f for f in ("Info.plist", "config.plist", "Icon-60@2x.png", "Icon-76.png", "Icon-76@2x.png")]


def python():
    archive = BUILD / f"python-{PYTHON}.zip"
    if not archive.exists():
        urllib.request.urlretrieve(f"https://www.python.org/ftp/python/{PYTHON}/python-{PYTHON}-embed-amd64.zip", archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != PYTHON_SHA256: sys.exit("archive Python inattendue")
    with zipfile.ZipFile(archive) as z: z.extractall(OUT / "runtime")
    pth = next((OUT / "runtime").glob("python*._pth"))
    pth.write_text(f"{pth.stem}.zip\n.\nLib\\site-packages\n..\n", encoding="utf-8")


def studio():
    """iPad Screen Studio. Les chemins de ce PC sont retirés du programme."""
    env = {**os.environ, "RUSTFLAGS": f"--remap-path-prefix={Path.home()}=~"}
    subprocess.run(["cargo", "build", "--release", "--locked"], cwd=ROOT / "studio", env=env, check=True)
    exe = ROOT / "studio/target/release/ipad-studio.exe"
    if Path.home().name.encode() in exe.read_bytes(): sys.exit("le programme contient un chemin personnel")
    shutil.copy2(exe, OUT / "ipad-studio.exe")


def main():
    version = sys.argv[1]
    shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True); DIST.mkdir(exist_ok=True)
    python()
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--only-binary=:all:",
                    "--python-version", "3.14", "--platform", "win_amd64", "--target", SITE,
                    "-r", ROOT / "windows" / "requirements.txt"], check=True)
    shutil.rmtree(SITE / "bin", ignore_errors=True)
    for f in FILES:
        (OUT / f).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(ROOT / f, OUT / f)
    for f in ("ipad_screen.py", "THIRD-PARTY.md", "icon.ico"): shutil.copy2(ROOT / "windows" / f, OUT / f)
    studio()
    iscc = next(p for p in (Path(os.environ[v]) / d / "ISCC.exe" for v, d in (
        ("LOCALAPPDATA", "Programs/Inno Setup 6"), ("ProgramFiles(x86)", "Inno Setup 6"))) if p.exists())
    subprocess.run([iscc, "/Qp", f"/DVersion={version}", f"/DApp={OUT}", f"/O{DIST}", ROOT / "windows/tools/installer.iss"], check=True)
    # autocrlf désactivé : bash refuse les fins de ligne Windows
    subprocess.run(["git", "-c", "core.autocrlf=false", "-C", ROOT, "archive", f"--prefix=ipad-screen-{version}/",
                    "-o", DIST / f"ipad-screen-{version}-linux.tar.gz", "HEAD", ".", ":(exclude)windows", ":(exclude).github",
                    *(f":(exclude)dashboard/{f}" for f in ("win.py", "usbmux.py", "discord_rpc.py", "sounds.py", "test_win.py",
                    "buttons.windows.example.json", "config.windows.example.json"))], check=True)
    for f in sorted(DIST.glob(f"*{version}*")): print(f.name, f.stat().st_size // 1000, "Ko")


if __name__ == "__main__": main()
