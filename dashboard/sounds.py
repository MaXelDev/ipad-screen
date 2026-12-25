"""Bruitages. En vocal et avec Discord relié : passe par le soundboard de Discord, tout le salon entend.
Sinon : joué sur ce PC seulement. Les sons par défaut de Discord sont pris sur son serveur au premier usage, jamais fournis ici.
Tes sons : fichiers .mp3 ou .wav (Linux : .ogg, .opus et .flac aussi) dans le dossier « sons » des réglages."""
import os, pathlib, queue, re, shutil, subprocess, threading, urllib.request
import discord_rpc, providers
WIN = providers.WIN
if WIN: import ctypes

FOLDER = os.path.join(providers.DATA, "sons")
CACHE = os.path.join(providers.DATA, "cache")
KINDS = (".mp3", ".wav") if WIN else (".mp3", ".wav", ".ogg", ".opus", ".flac")
URL = "https://cdn.discordapp.com/soundboard-sounds/%s"
DEFAULTS = (("2", "PHAAAA"), ("7", "Ba dum tss"), ("5", "Trombone"), ("1", "Coin-coin"), ("3", "Grillons"), ("4", "Bravo"))
_play, _known = queue.Queue(), {}


def _mine():
    try: return sorted(f for f in os.listdir(FOLDER) if f.lower().endswith(KINDS))
    except OSError: return []


def listing():
    """Tuiles : sons par défaut, puis les fichiers perso, puis ceux des serveurs Discord."""
    _known.clear()
    for i, label in DEFAULTS: _known["s-" + i] = {"label": label, "icon": i, "sound": i, "guild": "0"}
    for f in _mine(): _known["s-f-" + (re.sub(r"[^a-z0-9]+", "-", f.lower()).strip("-"))] = {"label": os.path.splitext(f)[0], "icon": "", "file": os.path.join(FOLDER, f)}
    for s in discord_rpc.sounds:
        if s.get("guild_id") not in (None, "0", ""): _known["s-" + s["sound_id"]] = {"label": s.get("name", "?"), "icon": "", "sound": s["sound_id"], "guild": s["guild_id"]}
    return [{"id": k, "label": v["label"], "icon": v["icon"]} for k, v in _known.items()][:40]


def state():
    r = discord_rpc.state
    return {"list": listing(), "to": "all" if r.get("channel") else "linked" if r["status"] in ("ok", "closed") else "me"}


def path(sound):
    """Fichier local d'un son Discord, téléchargé une seule fois."""
    p = os.path.join(CACHE, "son-%s.mp3" % sound)
    if not os.path.exists(p):
        os.makedirs(CACHE, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(URL % sound, headers={"User-Agent": "ipad-screen"}), timeout=8) as r: data = r.read(2000000)
        with open(p + ".tmp", "wb") as f: f.write(data)
        os.replace(p + ".tmp", p)
    return p


def _mci(cmd):
    out = ctypes.create_unicode_buffer(128); code = ctypes.windll.winmm.mciSendStringW(cmd, out, 128, None)
    if code: raise OSError("lecture impossible (%d)" % code)
    return out.value


def _modern(p, volume=1):
    """Lecteur moderne de Windows, pour l'Ogg : le format des sons de serveurs Discord, inconnu de MCI."""
    from winrt.windows.foundation import Uri
    from winrt.windows.media.core import MediaSource
    from winrt.windows.media.playback import MediaPlayer
    m = MediaPlayer(); m.command_manager.is_enabled = False        # sinon le bruitage prendrait la place de la musique sur l'iPad
    m.volume = volume; m.source = MediaSource.create_from_uri(Uri(pathlib.Path(p).as_uri())); m.play()
    return m


def _ogg(p):
    with open(p, "rb") as f: return f.read(4) == b"OggS"


def _player():
    """MCI veut que tout se passe dans le même fil. Un nouveau son remplace le précédent."""
    modern = None
    while True:
        p = _play.get()
        try:
            try: _mci("close bruit")
            except OSError: pass
            if modern: modern.close(); modern = None
            if _ogg(p): modern = _modern(p); continue
            _mci('open "%s" type mpegvideo alias bruit' % p); _mci("play bruit")
        except Exception as e: print("bruitage :", type(e).__name__, e)


def _player_linux():
    """PipeWire lit tous ces formats. Un nouveau son remplace le précédent."""
    now = None
    while True:
        p = _play.get()
        if now and now.poll() is None: now.terminate()
        if now: now.wait()
        cmd = next((c for c in (["pw-play"], ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]) if shutil.which(c[0])), None)
        if not cmd: print("bruitage : installe pipewire-utils"); now = None; continue
        now = subprocess.Popen([*cmd, p], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def play(aid):
    s = _known.get(aid) or (listing() and _known.get(aid))
    if not s: return False
    if "sound" in s and discord_rpc.play(s["sound"], s["guild"]): return True
    _play.put(s.get("file") or path(s["sound"])); return True


def start():
    os.makedirs(FOLDER, exist_ok=True)
    threading.Thread(target=_player if WIN else _player_linux, daemon=True).start()
